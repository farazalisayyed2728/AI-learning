i am building a restaurant management ai agent system using langgraph.

i will ecplain you very clearly what i want and whatt is the architexture. i will also explain you the state and nodes and the edges . in the end i will give you test cases to simulate and to tell me whether they pass or not .

The rough plan is as follow .

there will be a user . when the node runs the user will give an order . this will be taken as an input which i will done 
this order should go to the llm 
the order as of now should contain dish and the required quantity .
for simplicity purpose for now we will limit the  order to oe pertivular dish and whatever the quantity user waht the llm will have to extract the order name and the qunatity from the user input .
if the user input is unrelated to food ordering the llm should not process that and tell the user same thing is i am AI of food ordering and not an general purpose LLM.

once the llm has the order dish and quantity it will send that to a node called order_confirm .
the task of this order to confirm is to look at the menu(i will tell you the menu later in this prompt).

then this node will decide one of 3 case.
1. order is available 
2. order is partially available means quantity is not suficiant 
3. order is not available at all (dish beign not in the menu or 0 quantity available )

it will put this in the status of the state .(i will tell you the exact content of the langgraph state as well).

once the llm Recieved this 
if the status is confirm means full availabe it should call anaother node called cook .
if the status is partial or not available it should again prompt the user to decide the user can either place a new order or can confirm if he wants to go a head with the partial order 

this order retries will be limited to 3 attempts meaning if after 3 attempts the user is not satisfied the system will come to the end node .

Now when the cook node is called there can be 2 cases . either the cook is done then the status will be ready 
and if the cook fails(we cane probability function). give 40% chance of fail and 60% chance of success.

if the cook fails there should be one more attempt allowed for cook to succeed . if the cook fails enev after these then the llm should issue an appology to user and come to End state .
if the cook succeeds , the status will be READY 
and the next node will be called which is served
similar to cook this is also has 2 cases
serve pass or serve fail

this also has 2 retry attempts 
if the serve fails 2 time then the llm should issue an apology to user and come to End state .

if the serve succeeds , the status should become complete the llm should issue a message to the user saying your order is complete .

if serve fails the cook should  be called one more time to retry 
node that if cook has exhausted its retry attempt then it should not coon again and llm issue an apology and come to end state.

NOW THE STATE OF LANGGRAPH

there should be a annotated message between llm and user 

there should be order details

dish name as str
required quantity as int 
available quantity as string 
order_confirm will write the available quantity by reading the menu 
the llm should get to know the order confirm status by reading the state

if a dish is not available in the menu then order_confirm write 0 as avail quantity 

then there should be status 
each node will update the status as specified in the abouve rules
then retry attemots which are 3
cook retry attemps which are 2 
serve retry attemps which are 2

each time a failure happends and a node is retrying it should be decreament the counter 
if any retry counter becomes 0 it means ir is over .
llm should understant whether it has to give a retry or issue apology by reading this counter 
in the end there should be final result whether order was completed or not.


Write the code and ask if there are any open question from your side then ask i will give you some test scnarios to test later on.

TC1:
a user ask unrelated question then he places a order which is partial then he reject the partial and want to order again 
again he orders a dish which is not available expected end due to order retry .

TC2 :
user place a order which can be available cook makes it fails once cooks again success serve fails once cook retries success serve does success overall success.

TC3 :
user order partial 
does not want partial order again fully available cook makes it fails make again success serve fails cook retries success serve fails again cook does not retry due to cook retry exhause overall fail