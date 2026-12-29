"""LangGraph loop for the PM agent: think, use a tool, think again. It stops for approval, at the answer, or after `turns`."""

import time
from typing import Dict, List, Optional, TypedDict

from langgraph.graph import END, StateGraph

from agents import pm_agent
from agents.agent_tools import TOOLS, ToolContext, ToolError, call


class AgentState(TypedDict, total=False):
    goal: str
    steps: List[Dict]
    pending: Optional[Dict]
    answer: Optional[str]
    warnings: List[str]
    status: str  # running, awaiting_approval, done
    turns: int
    move: Dict


def make_step(steps: List[Dict], move: Dict, result: str, ok: bool, started: float) -> Dict:
    return {
        "n": len(steps) + 1, "tool": move["tool"], "args": move.get("args", {}), "why": move.get("why", ""), "by": move.get("by", "rules"),
        "result": result, "ok": ok, "ms": round((time.perf_counter() - started) * 1000),
        "in_chars": move.get("in_chars", 0), "out_chars": move.get("out_chars", 0),
    }


def build_agent_graph(ctx: ToolContext):
    def think(state: AgentState) -> AgentState:
        started = time.perf_counter()
        move = {**pm_agent.decide(state["goal"], state["steps"], ctx), "started": started}
        return {"move": move, "turns": state["turns"] - 1}

    def act(state: AgentState) -> AgentState:
        """Run a read tool. For a tool that changes the workspace, only prepare the question for the PM."""
        move, steps = state["move"], state["steps"]
        tool, args = move["tool"], move.get("args", {})
        try:
            if pm_agent.already_done(steps, tool, args):
                raise ToolError("This step already worked. Use its result, or finish.")
            if any(s["tool"] == tool and s["args"] == args and s["by"] == "pm" for s in steps):
                raise ToolError("The PM already declined this. Do something else, or finish.")
            if tool in TOOLS and TOOLS[tool].needs_approval:
                question = {k: v for k, v in move.items() if k != "started"}
                preview = call(ctx, tool, args, preview=True)
                if tool in pm_agent.ASKS_FOR and not pm_agent.ASKS_FOR[tool].search(state["goal"]):
                    preview += "\nYour goal did not ask for this. Decline it if you don't need it."
                return {"pending": {**question, "preview": preview}, "status": "awaiting_approval"}
            result, ok = call(ctx, tool, args), True
        except ToolError as exc:
            result, ok = str(exc), False
        return {"steps": [*steps, make_step(steps, move, result, ok, move["started"])]}

    def finish(state: AgentState) -> AgentState:
        move, steps = state["move"], state["steps"]
        if move["by"] == "llm" and not any(s["ok"] for s in steps):
            refused = {**move, "tool": "finish", "args": {}}
            return {"steps": [*steps, make_step(steps, refused, "Read the workspace before answering.", False, move["started"])]}
        answer, notes = pm_agent.check_answer(move["answer"], state["goal"], steps)
        if move.get("limit"):
            notes.append(f"The agent stopped after {pm_agent.MAX_STEPS} steps, so the goal may not be complete.")
        return {"answer": answer, "warnings": notes, "status": "done"}

    def again(state: AgentState) -> str:
        return "think" if state["status"] == "running" and state["turns"] > 0 else END

    graph = StateGraph(AgentState)
    for name, node in (("think", think), ("act", act), ("finish", finish)):
        graph.add_node(name, node)
    graph.set_entry_point("think")
    graph.add_conditional_edges("think", lambda s: "finish" if "answer" in s["move"] else "act", {"act": "act", "finish": "finish"})
    graph.add_conditional_edges("act", again, {"think": "think", END: END})
    graph.add_conditional_edges("finish", again, {"think": "think", END: END})
    return graph.compile()
