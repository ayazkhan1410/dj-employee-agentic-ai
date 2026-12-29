from support.utils.tools import (
    check_delivery_status,
    get_order_details,
    get_refund_history,
    get_user_refund_risk,
    search_knowledge_base
)


def execute_tool(tool_name, tool_input):
    print(f"EXECUTING TOOL ===== {tool_name} | input={tool_input}")

    if tool_name == "get_order_details":
        return get_order_details(tool_input["order_id"])

    if tool_name == "get_refund_history":
        return get_refund_history(tool_input["user_id"])

    if tool_name == "check_delivery_status":
        return check_delivery_status(tool_input["tracking_number"])

    if tool_name == "search_knowledge_base":
        return search_knowledge_base(tool_input["query"])

    if tool_name == "escalate_to_manager":
        from support.utils.agent_v2 import manager_support_agent_v2

        case_summary = tool_input["case_summary"]
        print("ESCALATING TO MANAGER ======", case_summary)
        decision = manager_support_agent_v2(
            case_summary,
            tool_input["user_id"],
            tool_input["conversation_id"],
        )
        print("MANAGER DECISION =====", decision)
        return decision

    if tool_name == "escalate_to_risk":
        from support.utils.agent_v2 import risk_support_agent_v2

        user_id = tool_input["user_id"]
        print("CONSULTING RISK AGENT FOR USER =====", user_id)
        verdict = risk_support_agent_v2(
            user_id, tool_input["conversation_id"],
        )
        print("RISK AGENT VERDICT ======", verdict)
        return verdict

    if tool_name == "get_user_refund_risk":
        return get_user_refund_risk(tool_input["user_id"])

    raise ValueError(f"Unknown tool: {tool_name}")
