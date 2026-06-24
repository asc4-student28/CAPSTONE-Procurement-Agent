# scratch_test.py: delete before Session 4
import asyncio
from agent import agent
from models import PurchaseRequest

# REQ-001: straightforward approve
req = PurchaseRequest(
   request_id="REQ-001",
    requestor="j.smith@fedex.com",
    cost_center_id="CC-001",
    vendor_name="Delta Fleet Parts",
    vendor_id="V-013",
    category="fleet_parts",
    item_description="Standard fleet maintenance replacement parts",
    quantity=10,
    unit_price=125.00,
    total_amount=1250.00,
    amount=1250.00,
)

async def main():
    result = await agent.run(str(req))
    print(result.output, flush=True)

asyncio.run(main())