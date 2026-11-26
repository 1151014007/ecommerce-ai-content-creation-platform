from typing import TypedDict

from langgraph.graph import END, START, StateGraph


class CreationState(TypedDict, total=False):
    messages: list
    raw: dict
    result: dict


async def create_graph(messages, infer, validate):
    """Finite two-step graph. The infer closure must use a durable job step key."""
    async def generate(state):
        return {'raw': await infer(state['messages'])}

    async def check(state):
        return {'result': validate(state['raw'])}

    graph = StateGraph(CreationState)
    graph.add_node('generate', generate)
    graph.add_node('check', check)
    graph.add_edge(START, 'generate')
    graph.add_edge('generate', 'check')
    graph.add_edge('check', END)
    state = await graph.compile().ainvoke({'messages': messages})
    return state['result']
