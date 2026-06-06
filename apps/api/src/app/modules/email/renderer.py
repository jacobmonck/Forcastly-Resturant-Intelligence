from __future__ import annotations

from app.modules.ordering.models import SupplierOrder


def render_supplier_order_email(order: SupplierOrder, supplier_name: str) -> tuple[str, str]:
    """Return (html_body, text_body) for a supplier order email."""
    lines_html = ""
    lines_text = ""

    for line in order.lines:
        lines_html += (
            f"<tr><td>{line.ingredient_id}</td>"
            f"<td>{line.cases_to_order}</td>"
            f"<td>{line.case_size} {line.case_unit}</td>"
            f"<td>{line.total_units:.1f}</td>"
            f"<td>${(line.line_total or 0.0):.2f}</td>"
            f"<td>{line.reason or ''}</td></tr>"
        )
        lines_text += (
            f"  - {line.cases_to_order} case(s) x {line.case_size} {line.case_unit} "
            f"(total: {line.total_units:.1f}) ${(line.line_total or 0.0):.2f}\n"
            f"    {line.reason or ''}\n"
        )

    html = f"""
<html><body>
<h2>Supplier Order — {supplier_name}</h2>
<p>Order ID: {order.id}</p>
<p>Total Amount: ${(order.total_amount or 0.0):.2f}</p>
<table border="1" cellpadding="6">
<thead>
  <tr>
    <th>Ingredient</th><th>Cases</th><th>Case Size</th>
    <th>Total Units</th><th>Line Total</th><th>Reason</th>
  </tr>
</thead>
<tbody>
{lines_html}
</tbody>
</table>
<p>Please confirm receipt of this order.</p>
</body></html>
"""

    text = f"""Supplier Order — {supplier_name}
Order ID: {order.id}
Total Amount: ${(order.total_amount or 0.0):.2f}

Items:
{lines_text}
Please confirm receipt of this order.
"""
    return html.strip(), text.strip()
