from typing import TypedDict
from langgraph.graph import END,StateGraph

class State(TypedDict):
    number : int

def double(State:State) ->dict:
    boardnum=State["number"]
    newnum = boardnum * 2
    print("in double")
    print(boardnum)
    return{"number" : newnum} 

def finish(State:State) -> dict:
    boardnum=State["number"]
    print("in finish")
    print(boardnum)
    return{"number" : boardnum } 

def decision(State:State) -> str:
    if State["number"] < 100:
        return "double"
    else:
        return "finish"

builder = StateGraph(State) #initialize kar deta hai 
builder.add_node("double",double)
builder.add_node("finish",finish)


#entry point 
builder.set_entry_point("double")

builder.add_conditional_edges(
    "double",
    decision,
    {"double" : "double" , "finish" : "finish"},
    
    )

builder.add_edge("finish",END)
graph=builder.compile()

if __name__ == "__main__":
    result=graph.invoke({"number" : 5 , "log" : ""})

