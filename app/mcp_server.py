# ruff: noqa
import sys
from mcp.server.fastmcp import FastMCP

# Initialize FastMCP server
mcp = FastMCP("BizPilot AI Chief of Staff MCP Server")

# Mock data
MOCK_SALES = [
    {"date": "2026-07-01", "revenue": 1200.0, "orders": 15, "category": "Electronics"},
    {"date": "2026-07-02", "revenue": 1450.0, "orders": 18, "category": "Electronics"},
    {"date": "2026-07-03", "revenue": 950.0, "orders": 12, "category": "Apparel"},
    {"date": "2026-07-04", "revenue": 1800.0, "orders": 22, "category": "Home Decor"},
    {"date": "2026-07-05", "revenue": 2100.0, "orders": 25, "category": "Electronics"},
]

MOCK_INVENTORY = [
    {"item_id": "item_101", "name": "Wireless Charger", "stock": 5, "price": 25.0, "reorder_level": 10},
    {"item_id": "item_102", "name": "USB-C Cable", "stock": 45, "price": 10.0, "reorder_level": 15},
    {"item_id": "item_103", "name": "Leather Wallet", "stock": 8, "price": 45.0, "reorder_level": 8},
    {"item_id": "item_104", "name": "Desk Lamp", "stock": 12, "price": 35.0, "reorder_level": 5},
]

MOCK_FEEDBACK = [
    {"customer": "Alice", "email": "alice@example.com", "sentiment": "Positive", "comment": "Loved the fast delivery of the wireless charger! Perfect condition."},
    {"customer": "Bob", "email": "bob@example.com", "sentiment": "Negative", "comment": "The USB-C cable was defective on arrival. Requesting replacement."},
    {"customer": "Charlie", "email": "charlie@example.com", "sentiment": "Neutral", "comment": "Leather wallet is nice but color was slightly lighter than picture."},
]

MOCK_EVENTS = []

# Expose 3-5 domain-specific tools

@mcp.tool()
def get_sales_data(category: str = "") -> dict:
    """Retrieve recent sales data, filtered optionally by product category.

    Args:
        category: Filter by specific category (e.g. 'Electronics', 'Apparel'). Leave empty for all.
    """
    filtered = [s for s in MOCK_SALES if not category or s["category"].lower() == category.lower()]
    total_rev = sum(s["revenue"] for s in filtered)
    total_ord = sum(s["orders"] for s in filtered)
    return {
        "status": "success",
        "category_filter": category or "All",
        "total_revenue": total_rev,
        "total_orders": total_ord,
        "sales_records": filtered
    }

@mcp.tool()
def get_inventory_status() -> dict:
    """Check current stock levels for all products, indicating items that are low in stock."""
    low_stock = [i for i in MOCK_INVENTORY if i["stock"] <= i["reorder_level"]]
    return {
        "status": "success",
        "total_items": len(MOCK_INVENTORY),
        "low_stock_items": low_stock,
        "inventory": MOCK_INVENTORY
    }

@mcp.tool()
def get_customer_feedback() -> dict:
    """Fetch recent customer communications and emails to monitor satisfaction levels."""
    return {
        "status": "success",
        "total_feedbacks": len(MOCK_FEEDBACK),
        "feedback": MOCK_FEEDBACK
    }

@mcp.tool()
def schedule_business_event(title: str, date_time: str, description: str) -> dict:
    """Schedule a business meeting, reminder, or operational task in the calendar.

    Args:
        title: Title of the meeting or task.
        date_time: Date and time of the event (ISO format or string).
        description: Description/agenda for the event.
    """
    event = {
        "id": len(MOCK_EVENTS) + 1,
        "title": title,
        "date_time": date_time,
        "description": description
    }
    MOCK_EVENTS.append(event)
    return {
        "status": "success",
        "message": f"Successfully scheduled event: {title}",
        "event_details": event
    }

@mcp.tool()
def simulate_what_if_scenario(pricing_change_percentage: float, volume_change_percentage: float) -> dict:
    """Simulate the financial impact of changing product prices and sales volumes on daily revenue.

    Args:
        pricing_change_percentage: Expected change in average price (e.g. 5.0 for +5%, -10.0 for -10%).
        volume_change_percentage: Expected change in sales volume (e.g. 10.0 for +10%, -5.0 for -5%).
    """
    base_avg_revenue = sum(s["revenue"] for s in MOCK_SALES) / len(MOCK_SALES)
    # New Revenue = Base Revenue * (1 + price_change) * (1 + volume_change)
    p_factor = 1 + (pricing_change_percentage / 100.0)
    v_factor = 1 + (volume_change_percentage / 100.0)
    projected_avg_revenue = base_avg_revenue * p_factor * v_factor
    revenue_delta = projected_avg_revenue - base_avg_revenue
    
    return {
        "status": "success",
        "base_average_daily_revenue": round(base_avg_revenue, 2),
        "projected_average_daily_revenue": round(projected_avg_revenue, 2),
        "estimated_daily_revenue_change": round(revenue_delta, 2),
        "pricing_adjustment": f"{pricing_change_percentage}%",
        "volume_adjustment": f"{volume_change_percentage}%"
    }

if __name__ == "__main__":
    mcp.run()
