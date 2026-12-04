we want to make an coding agent in python ,which can solve simple bug we will use the groq llm for this . see in the past files .
and we will use the same 
the llm have the some tool which will help in solving the bug .
one tool can be search files which lists path of files which are related to the hug as per the llm we need search in file tool which can give line numbers related to the bug we need replace which allows replacing a line with another line .

to test this ,
i want to test this myself . prepare a simple cpp file and writeboillerplate code in it . do not introduce any bugs now i will introduce the bug and test it myself.

i want to give the bug in simple english in cli and the llm and thetool should solve it . 
make the system without langgraph and keep it simple 
also there will be a max rety of 3 times .if llm cant solve the bug inside this limit it should be prinit a message saying that it cant not solve the bug .
also there should be clear print statement saying which tool was called each step. we want to understand the flow completely as soon as i change the ccp sile and run the agent it should ask me my bug. after i give my big  , it should begin solving it.

do not write any test case now ,
if anything is unclear just ask me .