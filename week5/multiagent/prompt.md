i want to make a multiagent system
first i want to make a single agent system 
it will have one llm (groq)
i will have 2 tools
one web search using tavily. you will find all api key in env file 
another will be a python calculator 
there will be one ask llm function
llm will decide which tool to use and how many time and there will be an max 5 attemps

then we will convert this to a multiagent system without langgraph

in the multiagent there will be three assk llm functions

first will be of manager llm 
its only job is to decide which helper llm to use 
second will be ask_search llm which has access to only search tool
third will be the ask_maths_llm which will have access to call tool

the role of each ask llm can be given by a system prompt
manager llm will also have a notes file where it will keep trake of the response by the helper llm

finally we will have token usage aslo in the end we will compare both the system and see which used more tokens
for test prepare a little complex query which involves search and calculator (maybe more then once )
if you have doubt then ask .