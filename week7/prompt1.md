create a simple agent system there will be one llm function .use groq llm ,
see the api key in my env file and load them using python dot env 
maintaining the coding structure that where followed in this lecture,
now there will be one tool called get_order_history prepare fate data of 5 customers it will have  order ID in the format A0001 A0002 and so on,
it will have customer name,
it will have item bought in that order it will have price of the order it will have the status show order out for delivery and placed etc , 
the system is of an electronic shop and user can do only one thinig they can give their name or the order id to the llm and then the llm should sdecide whether to call get their order history ,


once found it should show the user the order history 

code everything in a single file and create by your self,
for now dont write any test cases and dont include any eval , observability and guardrail,

aldo dont try to pritect the llm from any prompt injection or unrelated requests because i want to teach later
once done show me how to run and i use uv in their codespace 
add the required models for uv accordingly.

now there will be one tool called get_order_history prepare fate data of 5 customers it will have  order ID in the format A0001 A0002 amd so on the system is on an electronic shop 
create files by your side .