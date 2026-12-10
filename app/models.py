from decimal import Decimal
from typing import Literal
from pydantic import BaseModel, Field


class Item(BaseModel):
    sku: str = ''
    description: str = ''
    quantity: Decimal | None = Field(default=None, ge=0)
    hs_code: str = ''
    unit: str = ''
    unit_price: Decimal | None = Field(default=None, ge=0)
    amount: Decimal | None = Field(default=None, ge=0)
    net_weight_kg: Decimal | None = Field(default=None, ge=0)
    gross_weight_kg: Decimal | None = Field(default=None, ge=0)
    country_of_origin: str = ''


class Document(BaseModel):
    kind: Literal['invoice', 'packing_list', 'waybill', 'unknown'] = 'unknown'
    invoice_number: str = ''
    gross_weight_kg: Decimal | None = Field(default=None, ge=0)
    net_weight_kg: Decimal | None = Field(default=None, ge=0)
    items: list[Item] = Field(default_factory=list)
    exporter: str = ''
    exporter_address: str = ''
    exporter_email: str = ''
    consignee: str = ''
    consignee_address: str = ''
    invoice_date: str = ''
    issue_date: str = ''
    packing_list_number: str = ''
    purchase_order: str = ''
    shipment_reference: str = ''
    incoterms: str = ''
    transport_mode: str = ''
    country_of_origin: str = ''
    payment_terms: str = ''
    currency: str = ''
    subtotal: Decimal | None = Field(default=None, ge=0)
    tax: Decimal | None = Field(default=None, ge=0)
    invoice_total: Decimal | None = Field(default=None, ge=0)
    total_quantity: Decimal | None = Field(default=None, ge=0)
    package_count: int | None = Field(default=None, ge=0)
    package_type: str = ''
    shipping_marks: str = ''
    package_dimensions: str = ''
    volume_m3: Decimal | None = Field(default=None, ge=0)
    shipment_notes: str = ''
