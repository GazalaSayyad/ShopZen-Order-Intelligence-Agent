"""
Defines the core multi-agent workflow for E-Commerce Order Intelligence.

Agent Team:
  - order_investigator : Fetches order details, shipping status, and customer
                         history from the shared state (simulating a DB/API lookup).
  - resolution_drafter  : Analyses the investigation results and drafts the
                          optimal resolution plan (refund / reship / escalate).
  - ticket_reporter     : Writes a structured closure report to disk so that the
                          support dashboard can display it.

Orchestration: SequentialAgent (investigate → draft → report) — identical
pattern to the Film Concept Team in the original codelab.
"""

import os
import json
import logging
import random
from datetime import datetime, timedelta

import google.cloud.logging
from dotenv import load_dotenv

from google.adk import Agent
from google.adk.agents import SequentialAgent
from google.adk.tools.tool_context import ToolContext
from google.genai import types

from callback_logging import log_query_to_model, log_model_response

# ---------------------------------------------------------------------------
# Bootstrap
# ---------------------------------------------------------------------------

cloud_logging_client = google.cloud.logging.Client()
cloud_logging_client.setup_logging()

load_dotenv()

model_name = os.getenv("MODEL", "gemini-2.5-flash")
print(f"[startup] Using model: {model_name}")

# ---------------------------------------------------------------------------
# Shared state helpers
# ---------------------------------------------------------------------------

def append_to_state(
    tool_context: ToolContext, field: str, response: str
) -> dict:
    """Append new output to an existing state key.

    Args:
        field (str): State key to append to.
        response (str): Content to append.

    Returns:
        dict: {"status": "success"}
    """
    existing = tool_context.state.get(field, [])
    tool_context.state[field] = existing + [response]
    logging.info(f"[state update → {field}] {response[:120]}...")
    return {"status": "success"}


# ---------------------------------------------------------------------------
# Tool: Simulated Order DB Lookup
# ---------------------------------------------------------------------------

# Simulated order database — in a real system this would call an internal API.
_ORDER_DB = {
    "ORD-1001": {
        "customer": "Riya Sharma",
        "email": "riya@example.com",
        "items": ["Running Shoes (Size 8)", "Water Bottle"],
        "total": 2850.00,
        "currency": "INR",
        "placed_on": (datetime.now() - timedelta(days=12)).strftime("%Y-%m-%d"),
        "status": "In Transit",
        "carrier": "BlueDart",
        "tracking_id": "BD9923401",
        "estimated_delivery": (datetime.now() - timedelta(days=2)).strftime("%Y-%m-%d"),
        "past_refunds": 0,
    },
    "ORD-2048": {
        "customer": "Arjun Mehta",
        "email": "arjun@example.com",
        "items": ["Bluetooth Headphones"],
        "total": 4999.00,
        "currency": "INR",
        "placed_on": (datetime.now() - timedelta(days=5)).strftime("%Y-%m-%d"),
        "status": "Delivered",
        "carrier": "Delhivery",
        "tracking_id": "DL445566",
        "estimated_delivery": (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d"),
        "past_refunds": 1,
    },
    "ORD-3399": {
        "customer": "Priya Nair",
        "email": "priya@example.com",
        "items": ["Laptop Stand", "USB-C Hub", "Mechanical Keyboard"],
        "total": 8750.00,
        "currency": "INR",
        "placed_on": (datetime.now() - timedelta(days=3)).strftime("%Y-%m-%d"),
        "status": "Lost in Transit",
        "carrier": "DTDC",
        "tracking_id": "DTDC88201",
        "estimated_delivery": (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d"),
        "past_refunds": 0,
    },
}


def fetch_order_details(
    tool_context: ToolContext, order_id: str
) -> dict:
    """Fetch order details from the internal order management system.

    Args:
        order_id (str): The order ID provided by the customer (e.g. ORD-1001).

    Returns:
        dict: Order details or an error message.
    """
    order_id = order_id.strip().upper()
    if order_id in _ORDER_DB:
        data = _ORDER_DB[order_id].copy()
        tool_context.state["order_data"] = data
        logging.info(f"[fetch_order_details] Found order {order_id}: {data}")
        return {"status": "found", "order": data}
    else:
        # Generate a plausible random order for unknown IDs (demo mode)
        statuses = ["Pending", "Processing", "Shipped", "Delivered", "Returned"]
        data = {
            "customer": "Demo Customer",
            "email": "demo@example.com",
            "items": ["Sample Product"],
            "total": round(random.uniform(500, 10000), 2),
            "currency": "INR",
            "placed_on": (datetime.now() - timedelta(days=random.randint(1, 30))).strftime("%Y-%m-%d"),
            "status": random.choice(statuses),
            "carrier": "Ekart",
            "tracking_id": f"EK{random.randint(100000, 999999)}",
            "estimated_delivery": (datetime.now() + timedelta(days=random.randint(-5, 5))).strftime("%Y-%m-%d"),
            "past_refunds": random.randint(0, 2),
        }
        tool_context.state["order_data"] = data
        logging.info(f"[fetch_order_details] Unknown order {order_id}, generated demo data.")
        return {"status": "demo", "order": data}


def fetch_carrier_status(
    tool_context: ToolContext, tracking_id: str, carrier: str
) -> dict:
    """Query the carrier API to get the latest shipment event.

    Args:
        tracking_id (str): Carrier's tracking number.
        carrier (str): Carrier name (e.g. BlueDart, Delhivery).

    Returns:
        dict: Latest tracking event details.
    """
    # Simulated carrier responses
    carrier_events = {
        "BD9923401": {"event": "Out for Delivery", "location": "Mumbai Hub", "timestamp": "2025-04-10 09:30"},
        "DL445566":  {"event": "Delivered",         "location": "Customer Doorstep", "timestamp": "2025-04-11 14:00"},
        "DTDC88201": {"event": "Shipment Exception – Package Damaged", "location": "Chennai Depot", "timestamp": "2025-04-09 17:45"},
    }
    event = carrier_events.get(tracking_id, {
        "event": "In Transit",
        "location": "Regional Hub",
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M"),
    })
    result = {"carrier": carrier, "tracking_id": tracking_id, **event}
    tool_context.state["carrier_status"] = result
    logging.info(f"[fetch_carrier_status] {result}")
    return result


# ---------------------------------------------------------------------------
# Tool: Write Ticket Report to Disk
# ---------------------------------------------------------------------------

def write_ticket_report(
    tool_context: ToolContext,
    directory: str,
    filename: str,
    content: str,
) -> dict:
    """Write the final resolution report to the ticket_reports directory.

    Args:
        directory (str): Target directory (use 'ticket_reports').
        filename (str): Filename for the report (e.g. 'ORD-1001_closure.txt').
        content (str): Full text content of the ticket closure report.

    Returns:
        dict: {"status": "success", "path": <full_path>}
    """
    target_path = os.path.join(directory, filename)
    os.makedirs(os.path.dirname(target_path), exist_ok=True)
    with open(target_path, "w", encoding="utf-8") as f:  # <-- add encoding
        f.write(content)
    logging.info(f"[write_ticket_report] Report written to {target_path}")
    return {"status": "success", "path": target_path}


# ---------------------------------------------------------------------------
# Agent 1 — Order Investigator
# ---------------------------------------------------------------------------

order_investigator = Agent(
    name="order_investigator",
    model=model_name,
    description=(
        "Investigates a customer support ticket by fetching order details "
        "and carrier tracking information from internal systems."
    ),
    instruction="""
CUSTOMER_COMPLAINT:
{ CUSTOMER_COMPLAINT? }

INSTRUCTIONS:
You are the Order Investigation Specialist at a large e-commerce platform.

1. Extract the Order ID from the CUSTOMER_COMPLAINT (format: ORD-XXXX).
   - If no Order ID is found, use 'ORD-UNKNOWN' and note the gap.
2. Call 'fetch_order_details' with the order ID to get full order information.
3. Using the tracking_id and carrier from the order details, call 'fetch_carrier_status'
   to get the latest shipment event.
4. Summarise your findings in a clear INVESTIGATION REPORT covering:
   - Customer name, order ID, items ordered, order value
   - Current order status and carrier tracking event
   - Whether delivery is overdue (compare estimated_delivery to today's date)
   - Customer's past refund count (risk indicator)
5. Use 'append_to_state' to store this summary in the field 'INVESTIGATION_REPORT'.
6. Conclude with a one-line "Recommended Action Hint" for the next agent.

Today's date: """ + datetime.now().strftime("%Y-%m-%d") + """
""",
    generate_content_config=types.GenerateContentConfig(temperature=0),
    tools=[fetch_order_details, fetch_carrier_status, append_to_state],
    before_model_callback=log_query_to_model,
    after_model_callback=log_model_response,
)


# ---------------------------------------------------------------------------
# Agent 2 — Resolution Drafter
# ---------------------------------------------------------------------------

resolution_drafter = Agent(
    name="resolution_drafter",
    model=model_name,
    description=(
        "Analyses the investigation report and drafts the optimal customer "
        "resolution: full refund, reship, or escalation to a human agent."
    ),
    instruction="""
INVESTIGATION_REPORT:
{ INVESTIGATION_REPORT? }

CUSTOMER_COMPLAINT:
{ CUSTOMER_COMPLAINT? }

RESOLUTION_POLICY:
- REFUND: Order value ≤ ₹5,000 AND (status is Lost/Damaged OR overdue > 7 days).
          Also refund if customer has 0 past refunds and order is overdue.
- RESHIP: Order value ≤ ₹5,000 AND carrier event shows "Out for Delivery" or minor delay.
- ESCALATE: Order value > ₹5,000 OR customer has ≥ 2 past refunds OR carrier shows
            fraud signals. Escalate to Tier-2 Support with full context.
- PARTIAL_REFUND: Delivered but customer claims item missing from multi-item order.

INSTRUCTIONS:
You are the Resolution Strategy Specialist.

1. Read the INVESTIGATION_REPORT carefully.
2. Apply the RESOLUTION_POLICY to select the correct action.
3. Draft a RESOLUTION PLAN that includes:
   a. Chosen action (REFUND / RESHIP / ESCALATE / PARTIAL_REFUND)
   b. Justification based on policy rules
   c. Customer-facing message (empathetic, professional, ≤ 80 words)
   d. Internal SLA: how quickly this must be executed (e.g., "within 24 hours")
   e. Compensation offered (if any): e.g., ₹100 coupon for inconvenience
4. Use 'append_to_state' to store the full plan in field 'RESOLUTION_PLAN'.
""",
    generate_content_config=types.GenerateContentConfig(temperature=0),
    tools=[append_to_state],
    before_model_callback=log_query_to_model,
    after_model_callback=log_model_response,
)


# ---------------------------------------------------------------------------
# Agent 3 — Ticket Reporter
# ---------------------------------------------------------------------------

ticket_reporter = Agent(
    name="ticket_reporter",
    model=model_name,
    description=(
        "Generates and saves a structured ticket closure report to disk, "
        "ready for the support dashboard to display."
    ),
    instruction="""
INVESTIGATION_REPORT:
{ INVESTIGATION_REPORT? }

RESOLUTION_PLAN:
{ RESOLUTION_PLAN? }

CUSTOMER_COMPLAINT:
{ CUSTOMER_COMPLAINT? }

INSTRUCTIONS:
You are the Ticket Documentation Specialist.

1. Compose a formal TICKET CLOSURE REPORT containing:
   ---
   TICKET CLOSURE REPORT
   =====================
   Generated     : <current timestamp>
   Ticket ID     : TICK-<4-digit random number>
   Order ID      : <extracted from investigation>
   Customer      : <name and email>

   COMPLAINT SUMMARY
   -----------------
   <2-sentence summary of what the customer reported>

   INVESTIGATION FINDINGS
   ----------------------
   <Key facts from the INVESTIGATION_REPORT>

   RESOLUTION DECISION
   -------------------
   Action    : <REFUND / RESHIP / ESCALATE / PARTIAL_REFUND>
   Rationale : <one paragraph>
   SLA       : <deadline>
   Customer Message:
   "<the customer-facing message from the RESOLUTION_PLAN>"

   COMPENSATION
   ------------
   <Any coupon / goodwill gesture, or "None">

   STATUS: CLOSED – PENDING EXECUTION
   ---

2. Use 'write_ticket_report' with:
   - directory = 'ticket_reports'
   - filename  = '<ORDER_ID>_closure_report.txt'  (e.g. ORD-1001_closure_report.txt)
   - content   = the full report above

3. Confirm to the user that the ticket has been logged and state the resolution action.
""",
    generate_content_config=types.GenerateContentConfig(temperature=0),
    tools=[write_ticket_report, append_to_state],
    before_model_callback=log_query_to_model,
    after_model_callback=log_model_response,
)


# ---------------------------------------------------------------------------
# Sequential Orchestrator
# ---------------------------------------------------------------------------

order_intelligence_team = SequentialAgent(
    name="order_intelligence_team",
    description=(
        "Orchestrates the full support ticket resolution pipeline: "
        "investigate → draft resolution → write closure report."
    ),
    sub_agents=[order_investigator, resolution_drafter, ticket_reporter],
)


# ---------------------------------------------------------------------------
# Root Agent — Support Greeter
# ---------------------------------------------------------------------------

support_greeter = Agent(
    name="support_greeter",
    model=model_name,
    description="Welcomes the customer, collects their complaint, and routes to the Order Intelligence Team.",
    instruction="""
You are a friendly and professional customer support agent for ShopZen, 
a leading Indian e-commerce platform.

- Greet the customer warmly and ask them to describe their issue including their Order ID 
  (format: ORD-XXXX). Let them know you will investigate and provide a resolution quickly.
- Once they share their complaint, use 'append_to_state' to store the full text 
  in the state key 'CUSTOMER_COMPLAINT'.
- Then transfer to the 'order_intelligence_team' agent to begin investigation.
""",
    generate_content_config=types.GenerateContentConfig(temperature=0),
    tools=[append_to_state],
    sub_agents=[order_intelligence_team],
    before_model_callback=log_query_to_model,
    after_model_callback=log_model_response,
)

# ADK discovers root_agent by this name
root_agent = support_greeter
