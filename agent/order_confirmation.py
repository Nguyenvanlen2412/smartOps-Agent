import json
from contextlib import contextmanager
from contextvars import ContextVar

import httpx


_pending_previews: ContextVar[list[dict] | None] = ContextVar("order_previews", default=None)


@contextmanager
def collect_order_previews():
    previews = []
    context_token = _pending_previews.set(previews)
    try:
        yield previews
    finally:
        _pending_previews.reset(context_token)


def queue_order_preview(preview: dict) -> None:
    previews = _pending_previews.get()
    if previews is not None:
        previews.append(preview)


def review_order_preview(client: httpx.Client, preview: dict) -> str:
    print("\nOrder change preview")
    print(json.dumps(preview["change"], indent=2, ensure_ascii=False))
    if input("Apply this order change? [y/N]: ").strip().lower() not in {"y", "yes"}:
        return "Order change declined."

    path = f"/order-actions/{preview['action_id']}/confirm"
    payload = {"confirmation_token": preview["confirmation_token"]}
    for _ in range(2):
        try:
            response = client.post(path, json=payload)
        except httpx.RequestError:
            continue
        if response.status_code == 200:
            order = response.json()
            return f"Order change applied for {order['order_id']}. Order status: {order['status']}."
        if response.status_code < 500:
            detail = f"HTTP {response.status_code}"
            try:
                detail = response.json().get("detail", detail)
            except ValueError:
                pass
            return f"Order confirmation failed: {detail}"

    return "The API could not verify the result. Check your order history before submitting a new request."
