"""
Module 11 REST API — /api/v1/contracts/*

Lifecycle: DRAFT -> SENT -> VIEWED -> SIGNED
                              |-> DECLINED / CHANGES_REQUESTED / EXPIRED
Illegal moves return 409 with an explanation rather than silently succeeding.
"""
from datetime import datetime

from flask import Blueprint, request, jsonify, Response

from ...extensions import db
from ...models import Contract, Quotation
from ...services import contract_service as svc
from ...services.contract_pdf import render_pdf

contracts_api = Blueprint("contracts_api", __name__, url_prefix="/api/v1/contracts")


def fail(message, status=400):
    return jsonify(ok=False, error=message), status


def client_ip():
    return request.headers.get("X-Forwarded-For", request.remote_addr or "")


def get_or_404(contract_no):
    return Contract.query.filter_by(contract_no=contract_no).first()


# --------------------------------------------------------------------------- #
@contracts_api.post("")
def create_contract():
    """Raise an agreement from an approved quotation."""
    payload = request.get_json(silent=True) or {}
    quotation_no = payload.get("quotation_no")
    if not quotation_no:
        return fail("Pass the quotation_no to build the contract from.", 400)

    quotation = Quotation.query.filter_by(quotation_no=quotation_no).first()
    if not quotation:
        return fail(f"No quotation found with number {quotation_no}.", 404)

    start_date = None
    if raw := payload.get("start_date"):
        try:
            start_date = datetime.strptime(raw, "%Y-%m-%d").date()
        except ValueError:
            return fail("start_date must be in YYYY-MM-DD format.", 400)

    try:
        contract = svc.create_from_quotation(
            quotation,
            payment_plan=payload.get("payment_plan", "30-50-20"),
            installation_days=int(payload.get("installation_days", 21)),
            start_date=start_date,
            actor=payload.get("actor", "sales"),
            ip=client_ip(),
        )
    except svc.ContractError as err:
        return fail(str(err), err.code)
    return jsonify(ok=True, data=contract.to_dict(deep=True)), 201


@contracts_api.get("")
def list_contracts():
    page = request.args.get("page", 1, type=int)
    per_page = min(request.args.get("per_page", 20, type=int), 100)
    query = Contract.query.order_by(Contract.created_at.desc())
    if status := request.args.get("status"):
        query = query.filter(Contract.status == status.upper())
    if customer_id := request.args.get("customer_id", type=int):
        query = query.filter(Contract.customer_id == customer_id)
    pager = query.paginate(page=page, per_page=per_page, error_out=False)
    return jsonify(ok=True,
                   data=[c.to_dict() for c in pager.items],
                   meta={"page": pager.page, "pages": pager.pages,
                         "total": pager.total, "per_page": per_page})


@contracts_api.get("/<contract_no>")
def get_contract(contract_no):
    contract = get_or_404(contract_no)
    if not contract:
        return fail(f"No contract found with number {contract_no}.", 404)
    return jsonify(ok=True, data=contract.to_dict(deep=True))


@contracts_api.post("/<contract_no>/send")
def send_contract(contract_no):
    contract = get_or_404(contract_no)
    if not contract:
        return fail(f"No contract found with number {contract_no}.", 404)
    try:
        svc.send_to_customer(contract, actor=request.json.get("actor", "sales")
                             if request.is_json else "sales", ip=client_ip())
    except svc.ContractError as err:
        return fail(str(err), err.code)
    return jsonify(ok=True, data=contract.to_dict())


@contracts_api.post("/<contract_no>/view")
def view_contract(contract_no):
    contract = get_or_404(contract_no)
    if not contract:
        return fail(f"No contract found with number {contract_no}.", 404)
    svc.mark_viewed(contract, ip=client_ip())
    return jsonify(ok=True, data=contract.to_dict())


@contracts_api.post("/<contract_no>/sign")
def sign_contract(contract_no):
    contract = get_or_404(contract_no)
    if not contract:
        return fail(f"No contract found with number {contract_no}.", 404)
    payload = request.get_json(silent=True) or {}
    try:
        svc.sign(
            contract,
            signatory_name=payload.get("signatory_name"),
            cnic=payload.get("cnic"),
            agreed=bool(payload.get("agreed")),
            ip=client_ip(),
            user_agent=request.headers.get("User-Agent"),
        )
    except svc.ContractError as err:
        return fail(str(err), err.code)
    return jsonify(ok=True, data=contract.to_dict(deep=True),
                   receipt={"verification_code": contract.verification_code,
                            "document_hash": contract.document_hash,
                            "signed_at": contract.signed_at.isoformat()})


@contracts_api.post("/<contract_no>/decline")
def decline_contract(contract_no):
    contract = get_or_404(contract_no)
    if not contract:
        return fail(f"No contract found with number {contract_no}.", 404)
    payload = request.get_json(silent=True) or {}
    try:
        svc.decline(contract, reason=payload.get("reason", ""), ip=client_ip())
    except svc.ContractError as err:
        return fail(str(err), err.code)
    return jsonify(ok=True, data=contract.to_dict())


@contracts_api.post("/<contract_no>/request-changes")
def request_changes(contract_no):
    contract = get_or_404(contract_no)
    if not contract:
        return fail(f"No contract found with number {contract_no}.", 404)
    payload = request.get_json(silent=True) or {}
    try:
        svc.request_changes(contract, message=payload.get("message", ""), ip=client_ip())
    except svc.ContractError as err:
        return fail(str(err), err.code)
    return jsonify(ok=True, data=contract.to_dict())


@contracts_api.post("/<contract_no>/reissue")
def reissue_contract(contract_no):
    contract = get_or_404(contract_no)
    if not contract:
        return fail(f"No contract found with number {contract_no}.", 404)
    try:
        svc.reissue(contract, ip=client_ip())
    except svc.ContractError as err:
        return fail(str(err), err.code)
    return jsonify(ok=True, data=contract.to_dict())


@contracts_api.get("/<contract_no>/verify")
def verify_contract(contract_no):
    contract = get_or_404(contract_no)
    if not contract:
        return fail(f"No contract found with number {contract_no}.", 404)
    result = svc.verify(contract)
    code = request.args.get("code")
    if code and contract.verification_code and code.upper() != contract.verification_code:
        return jsonify(ok=True, data={"verified": False,
                                      "reason": "Verification code does not match."})
    return jsonify(ok=True, data=result)


@contracts_api.get("/<contract_no>/audit")
def audit_trail(contract_no):
    contract = get_or_404(contract_no)
    if not contract:
        return fail(f"No contract found with number {contract_no}.", 404)
    return jsonify(ok=True, data=[e.to_dict() for e in contract.events])


@contracts_api.get("/<contract_no>/pdf")
def contract_pdf(contract_no):
    contract = get_or_404(contract_no)
    if not contract:
        return fail(f"No contract found with number {contract_no}.", 404)
    buffer = render_pdf(contract)
    return Response(
        buffer.getvalue(),
        mimetype="application/pdf",
        headers={"Content-Disposition":
                 f'attachment; filename="{contract.contract_no}.pdf"'},
    )


@contracts_api.post("/expire-overdue")
def expire_overdue():
    """Housekeeping endpoint for the scheduler."""
    count = svc.expire_overdue()
    return jsonify(ok=True, data={"expired": count})
