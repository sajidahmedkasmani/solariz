"""Module 11 page routes."""
from flask import render_template, request, redirect, url_for, flash, abort

from . import contracts_bp
from ...models import Contract, Quotation
from ...services import contract_service as svc


def _ip():
    return request.headers.get("X-Forwarded-For", request.remote_addr or "")


@contracts_bp.get("/")
def index():
    """Staff view — every agreement and where it sits in the lifecycle."""
    status = request.args.get("status", "")
    query = Contract.query.order_by(Contract.created_at.desc())
    if status:
        query = query.filter(Contract.status == status.upper())
    contracts = query.all()
    counts = {}
    for c in Contract.query.all():
        counts[c.status] = counts.get(c.status, 0) + 1
    signed_value = sum(c.contract_value or 0 for c in Contract.query
                       .filter_by(status="SIGNED").all())
    return render_template("contracts/index.html", contracts=contracts,
                           counts=counts, active=status.upper(),
                           signed_value=signed_value,
                           approved_quotations=Quotation.query
                           .filter_by(status="APPROVED").all())


@contracts_bp.get("/<contract_no>")
def detail(contract_no):
    """Customer-facing agreement. Opening it moves SENT -> VIEWED."""
    contract = Contract.query.filter_by(contract_no=contract_no).first()
    if not contract:
        abort(404)
    svc.mark_viewed(contract, ip=_ip())
    verification = svc.verify(contract) if contract.status == "SIGNED" else None
    return render_template("contracts/detail.html", c=contract,
                           verification=verification, company=svc.COMPANY)


@contracts_bp.post("/create")
def create():
    quotation_no = request.form.get("quotation_no")
    quotation = Quotation.query.filter_by(quotation_no=quotation_no).first()
    if not quotation:
        flash(f"No quotation found with number {quotation_no}.", "error")
        return redirect(url_for("contracts.index"))
    try:
        contract = svc.create_from_quotation(
            quotation,
            payment_plan=request.form.get("payment_plan") or "30-50-20",
            installation_days=int(request.form.get("installation_days") or 21),
            actor="sales", ip=_ip(),
        )
    except svc.ContractError as err:
        flash(str(err), "error")
        return redirect(url_for("contracts.index"))
    flash(f"Agreement {contract.contract_no} drafted.", "ok")
    return redirect(url_for("contracts.detail", contract_no=contract.contract_no))


@contracts_bp.post("/<contract_no>/send")
def send(contract_no):
    contract = Contract.query.filter_by(contract_no=contract_no).first_or_404()
    try:
        svc.send_to_customer(contract, ip=_ip())
        flash("Sent to the customer for signature.", "ok")
    except svc.ContractError as err:
        flash(str(err), "error")
    return redirect(url_for("contracts.detail", contract_no=contract_no))


@contracts_bp.post("/<contract_no>/sign")
def sign(contract_no):
    contract = Contract.query.filter_by(contract_no=contract_no).first_or_404()
    try:
        svc.sign(contract,
                 signatory_name=request.form.get("signatory_name"),
                 cnic=request.form.get("cnic"),
                 agreed=request.form.get("agreed") == "on",
                 ip=_ip(), user_agent=request.headers.get("User-Agent"))
        flash(f"Agreement signed. Your verification code is {contract.verification_code}.", "ok")
    except svc.ContractError as err:
        flash(str(err), "error")
    return redirect(url_for("contracts.detail", contract_no=contract_no))


@contracts_bp.post("/<contract_no>/decline")
def decline(contract_no):
    contract = Contract.query.filter_by(contract_no=contract_no).first_or_404()
    try:
        svc.decline(contract, reason=request.form.get("reason", ""), ip=_ip())
        flash("Agreement declined. Your sales representative has been notified.", "ok")
    except svc.ContractError as err:
        flash(str(err), "error")
    return redirect(url_for("contracts.detail", contract_no=contract_no))


@contracts_bp.post("/<contract_no>/request-changes")
def request_changes(contract_no):
    contract = Contract.query.filter_by(contract_no=contract_no).first_or_404()
    try:
        svc.request_changes(contract, message=request.form.get("message", ""), ip=_ip())
        flash("Change request sent to sales.", "ok")
    except svc.ContractError as err:
        flash(str(err), "error")
    return redirect(url_for("contracts.detail", contract_no=contract_no))


@contracts_bp.post("/<contract_no>/reissue")
def reissue(contract_no):
    contract = Contract.query.filter_by(contract_no=contract_no).first_or_404()
    try:
        svc.reissue(contract, ip=_ip())
        flash(f"Reissued as version {contract.version}.", "ok")
    except svc.ContractError as err:
        flash(str(err), "error")
    return redirect(url_for("contracts.detail", contract_no=contract_no))
