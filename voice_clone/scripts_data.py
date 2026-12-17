"""Scripted scenes and unscripted 'How I Talk' prompts.

Scenes are real moments with a natural line to read. How I Talk prompts
have NO line on purpose: the words have to be the user's own, or the app
would be capturing how somebody else talks. Nothing here invents a
saying, catchphrase or nickname for the user.
"""
from __future__ import annotations

WORDS_PER_MINUTE = 135  # plain, unhurried talking; used only for estimates
MOODS = ["normal", "friendly", "serious", "excited", "frustrated",
         "tired", "joking"]
CONTEXTS = ["everyday", "explaining", "questions", "phone call", "teaching",
            "selling", "apologizing", "instructions", "bad news", "building",
            "cooking", "cars", "money and work", "family", "reaction"]
PEOPLE = ["anyone", "my kid", "my dog", "family", "best friend", "friend", "customer", "stranger"]

# mood | context | person | situation | line
_PACKS = {}
_PACKS[1] = [
"normal|building|anyone|Explaining what you are working on today|I am working on a program today, and the main part is finally coming together. It still needs testing, but I can see where it is going now, and that makes the rest easier.",
"friendly|everyday|friend|Somebody asks how your day is going|It has been a decent day so far. I got some work done, took the dog out for a while, and now I am trying to finish this before I make something to eat.",
"serious|money and work|customer|Talking plainly about a job and a deadline|I want to be straight with you about the timing. I can have the first version ready by Friday, but I need the files from you by Wednesday morning at the latest.",
"excited|building|friend|Something you built finally works|It works. I just ran the whole thing from the start and it did exactly what it was supposed to do. I have been chasing that problem for days, so yeah, I am happy.",
"frustrated|building|anyone|A program keeps failing for no clear reason|I have checked this three times and it still stops in the same place. I know the answer is in here somewhere, I just need to slow down and find what changed.",
"tired|everyday|family|Late at night, wrapping up for the day|I am worn out tonight, so I am going to save everything and stop here. If I keep pushing when I am this tired, I will just make mistakes I have to fix tomorrow.",
"joking|everyday|friend|Joking about the computer having a mind of its own|I swear this computer waits until I look away and then decides to do something new. Yesterday it was fine, today it has opinions, and nobody asked it for any of them.",
"normal|questions|stranger|Asking for directions and details|Can you tell me exactly where the office is, and what time somebody will be there? I do not want to drive all the way over and find out the door is locked.",
"friendly|phone call|customer|Answering a work phone call|Hello, thanks for calling me back so quickly today. I looked over what you sent last night, and I have a couple of questions before I give you a price.",
"normal|teaching|friend|Teaching somebody a basic computer step|Start by opening the folder, not the program. See the file with today's date on it? That is the new one. The old copy is still there, so do not delete anything yet.",
"serious|selling|customer|Explaining what a customer gets for the money|For two hundred dollars you get the finished tool, the install file, and a short guide with pictures. I will also fix anything that does not work the way we agreed.",
"normal|apologizing|friend|Apologizing for being late|I am sorry I am late. I should have called you when I knew I was running behind instead of hoping I would make it. That was on me, and I will do better.",
"normal|instructions|anyone|Giving clear instructions for a simple task|Turn the power off first, then wait a full minute. After that, unplug the black cable, check the end for damage, and plug it back in until you hear it click.",
"serious|bad news|family|Hearing that a plan fell through|Alright, I hear you. That is not what I wanted to hear, but I would rather know now than find out later. Give me a minute to think about what we do next.",
"friendly|family|my kid|Talking with your kid about their day|Come here and tell me about your day. What was the best part, what made you laugh, and did anything happen that you want me to know about before dinner?",
"normal|everyday|my dog|Talking to your dog before a walk|Alright, we are going outside. Let me get your leash and my shoes first. You have been patient all morning, so we will take the long way around this time.",
"normal|cars|friend|Talking about a car problem|There is a new noise from the front of the car, and it changes with speed. I want to look it over properly and check the simple things before I start buying parts.",
"friendly|cooking|family|Talking while cooking dinner|Dinner is almost ready. The chicken needs about ten more minutes, and I am keeping the rice covered so it stays hot. Somebody can set the plates out if they want.",
"normal|explaining|anyone|Explaining numbers, dates and money clearly|The meeting is on March fourteenth at nine thirty in the morning. The total was one hundred twenty five dollars and fifty cents, and forty dollars of that was already paid.",
"serious|questions|customer|Asking hard questions before starting work|Before I start, I need to know three things. Who is going to use this, what does it have to do on day one, and what happens if the internet goes down?",
"excited|money and work|friend|Good news about work coming in|I got the call today and they want me to start next week. It is real work, the pay is fair, and it is the kind of thing I actually know how to do.",
"normal|explaining|anyone|Wrapping up an explanation|That is the whole idea, plain and simple. Build the small version first, make sure it works for a real person, and then add the rest one piece at a time.",
]
_PACKS[2] = [
"normal|building|anyone|Planning a project out loud|Before I build anything, I write down what the thing has to do and what it does not need to do. That second list matters just as much, because every extra feature is another thing that can break, cost time, and confuse the person using it.",
"friendly|teaching|friend|Encouraging somebody learning a tool|You are closer than you think. The first time I used this, I clicked the wrong thing, lost my work, and had to start over. Save a copy first, then try it again slowly, and I will stay right here while you do it.",
"serious|phone call|stranger|Calling an office about paperwork|Hello, I am calling about the paperwork I sent in last week. I need to know if it arrived, whether anything is missing, and who I should talk to if there is a problem with it.",
"normal|cars|friend|Checking a car before a trip|Before we go anywhere, I want to check the oil, the coolant, and the air in all four tires. It takes ten minutes in the driveway, and it is a lot better than finding out something is wrong fifty miles from home.",
"joking|cooking|family|Joking while something is on the stove|Nobody touch that pan. I have been watching it like it owes me money, and the second I walk away it is going to burn just to prove a point. Two more minutes and everybody can stop asking me if it is done.",
"tired|building|anyone|Working late and knowing when to stop|I have been staring at this screen so long that the words are starting to run together. I am going to write down where I stopped, save two copies, and come back in the morning when my head is clear enough to trust.",
"excited|family|my kid|Proud of something your kid did|Look at that. You practiced, you stuck with it even when it was hard, and today you did it in front of everybody. I am proud of you, and you should be proud of yourself too, because you earned that.",
"frustrated|money and work|customer|Somebody keeps changing what they asked for|We agreed on the list before I started, and now the list keeps growing every time we talk. I can do the extra work, but we need to write it down and talk about the time and the price like adults.",
"normal|instructions|anyone|Explaining how to back up files|Plug in the drive and wait until its name shows up on the screen. Open it, make a folder with today's date, and copy the whole project into that folder. When it finishes, open two or three files to make sure they really copied.",
"friendly|questions|stranger|Asking a store worker for help|Excuse me, can you point me to the aisle with the extension cords? I need one about twenty five feet long, heavy enough for tools, and I would rather buy the right one once than come back here twice today.",
"serious|bad news|friend|A friend tells you something went wrong|I am sorry, man. I know how much work you put into that, and I know this is not the day you needed. You do not have to figure it all out tonight. Tell me what you need first, and we will start there.",
"normal|explaining|anyone|Explaining why testing matters|A program is not finished because it opened one time on my computer. I have to close it, open it again, click the wrong things, leave boxes empty, and see what a tired person would run into at eleven o'clock at night.",
"friendly|selling|customer|Showing a customer what you made|Let me show you instead of talking about it. You click this one button, pick your file, and the report comes out right here with the date on it. No account, no monthly bill, and nothing to install besides the program itself.",
"normal|apologizing|customer|Owning a mistake on a job|I need to own this one. I told you Thursday and I missed it, and you had to find that out from me late. The work will be in your hands tomorrow by noon, and I will call you myself when it is sent.",
"serious|building|anyone|Refusing to cut a corner|I am not shipping it like this. It might look finished on the screen, but I know where it breaks, and sending it out anyway would be lying to the person who trusts me. We fix the real problem first, then we talk about dates.",
"normal|everyday|my dog|Quiet moment with your dog|You are a good dog. You have been right next to me through all of it, good days and bad ones. Let me finish this one thing and then we will go outside and you can run around for a while.",
"excited|building|friend|An idea suddenly gets bigger|Wait, if this part works, then the other three things I wanted are not hard anymore. They can all use the same piece. That changes the whole plan, in a good way, and now I want to write it down before I lose it.",
"tired|everyday|family|Early morning, not awake yet|Give me a few minutes and a cup of coffee before we talk about anything serious. I barely slept, my eyes are not even open all the way, and whatever I say right now is not going to be my best thinking.",
"joking|building|friend|Laughing at your own mistake|I spent an hour looking for a broken wire, and the plug was sitting on the floor the whole time. An hour. I checked everything except the wall. If you tell anybody about this, at least make me sound smarter than that.",
"normal|questions|customer|Nailing down details and numbers|Is the budget five hundred total, or five hundred for the first part? And when you say the end of June, do you mean June thirtieth, or the last Friday? I am asking now so nobody is surprised later.",
"friendly|phone call|family|Catching up on the phone|Hey, it is me. I was just thinking about you and wanted to check in. How is everything at the house? I have been working a lot, but that is no excuse for going this long without calling you back.",
"serious|teaching|my kid|Teaching your kid something that matters|Listen to me for a second, because this matters. If you break something, you come and tell me. You might be in trouble for the thing, but you will never be in trouble with me for telling the truth about it.",
]
_PACKS[3] = [
"normal|explaining|anyone|Explaining a computer problem simply|The computer is not slow because it is old, it is slow because ten programs start every time you turn it on. We turn off the ones you never use, leave the ones you need, and then we restart it and time it together.",
"friendly|everyday|stranger|Small talk while waiting in line|This line has not moved in a while, has it? I picked the wrong time to come in here. At least the weather finally cleared up. Yesterday it rained so hard I thought the road by my place was going to flood.",
"serious|money and work|customer|Talking about getting paid|I am glad to do the work, and I will do it right, but I need half up front before I start. That protects both of us. You know I am serious, and I know the job is real before I give it my week.",
"excited|building|anyone|First look at something finished|Come look at this. That is the whole thing running on its own, start to finish, no help from me. A month ago this was a drawing on a piece of paper, and now you can click it and it actually does the job.",
"frustrated|cars|friend|A bolt that will not move|This bolt has been on here for ten years and it does not plan on leaving today. I already soaked it, I already heated it, and now I am trying not to round it off, because then a small job turns into a whole weekend.",
"tired|family|family|Asking for a quiet morning|I love you all, but I need this morning to be quiet. I was up half the night working, and if everybody starts asking me things at once, I am not going to have a good answer for any of you. Give me an hour.",
"joking|family|my kid|Being silly with your kid|You think you can beat me? You better stretch first, because I have been training for this my whole life. Alright, fine, you won that one, but I was going easy on you and we both know it. Run it back.",
"normal|questions|friend|Checking plans for the weekend|Are we still good for Saturday, and what time are you thinking? I need to know if I should bring my tools or just bring myself. Also, is anybody else coming, or is it only going to be the two of us out there?",
"normal|phone call|customer|Leaving a clear voicemail|Hi, I am calling about the estimate from Tuesday. It is about two fifteen on Thursday afternoon. Call me back when you get a chance, and if I do not answer, leave me a message and I will get right back to you.",
"friendly|teaching|my kid|Teaching your kid to use a tool safely|Hold it with both hands and keep your fingers back here, where I can see them. We go slow, we stop when I say stop, and if something feels wrong you let go and step back. That is not being scared, that is being smart.",
"normal|selling|customer|Answering a price question|I know it is more than the cheap one online. The difference is I set it up for your shop, I show your people how to use it, and when something goes wrong you call a person who already knows your name.",
"serious|apologizing|family|Making things right after an argument|I did not like how I talked to you yesterday. I was mad about the situation, but I took it out on you, and that was not fair. I am sorry. Can we sit down and talk about the actual problem like we should have?",
"normal|instructions|friend|Telling somebody how to find a place|Go past the gas station, take the second left after the bridge, and slow down because the driveway sneaks up on you. If you reach the church with the tall white steeple, you went about half a mile too far.",
"serious|bad news|customer|Telling a customer bad news honestly|I have to tell you something you are not going to like. The part we need is back ordered until the twenty eighth. I called three other places before I called you, and I have one option that costs more but gets here Friday.",
"normal|cooking|anyone|Explaining how you cook something|The trick is leaving it alone. People keep flipping it and poking at it, and then they wonder why it never gets a crust. Hot pan, dry meat, salt right before it goes in, and do not touch it for four full minutes.",
"friendly|building|friend|Asking a friend for a hand|Can you give me a hand with this on Sunday? It is not heavy, it is just awkward, and I need somebody holding the other end while I line it up. I will feed you, and I owe you one whenever you need it.",
"normal|explaining|anyone|Dates, times and measurements|We measured it twice. It is forty eight inches wide, seventy two inches tall, and about eighteen inches deep. The delivery is set for November third between eight and eleven, and somebody over eighteen has to be home to sign for it.",
"excited|money and work|family|First real sale|Somebody bought it. Not a friend doing me a favor, not family, a real stranger who saw it, wanted it, and paid for it. That is the first one, and I do not care how small it is, it proves the thing is real.",
"tired|building|anyone|Long day of fixing problems|Today was one problem hiding behind another problem. Every time I fixed something, the next thing showed up. I got through most of it, but I am done for tonight. The list will still be there in the morning, and so will I.",
"joking|everyday|my dog|Talking to your dog like a person|Alright, we need to talk about the couch. You have a bed, a good bed, and somehow I am the one sitting on the edge like a guest in my own house. Move over a little and we can both pretend this is fair.",
"serious|questions|stranger|Asking who is in charge|I am not trying to give anybody a hard time, I just need the person who can actually make a decision. Who is that, when will they be here, and can you write their name down for me so I am not starting over tomorrow?",
"normal|family|family|Making a plan together|Here is what I think we should do. We handle the important thing first thing in the morning, we eat after that, and the rest of the day stays open. That way nobody is rushing, and if something goes wrong we still have time.",
]
_PACKS[4] = [
"normal|building|anyone|Choosing the simple way to build it|There is a fancy way to do this and there is a simple way that works. I am picking the simple way. Fancy looks good in a video, but simple still works two years from now when nobody remembers how the fancy version was put together.",
"friendly|phone call|friend|Answering a friend who needs help|Yeah, I can come over. Give me about thirty minutes to finish what is in front of me and grab my tools. Do not take anything else apart until I get there, alright? We will look at it together and figure it out.",
"serious|explaining|customer|Explaining what is not included|I want this clear before we start, so there are no hard feelings later. The price covers the program, the setup, and one round of changes. New features after that are fine, I am happy to build them, but they are a separate job.",
"normal|cars|anyone|Describing a sound a car makes|It is not a knock and it is not a squeal. It is more like a whine that follows the engine speed, and it gets louder when the wheel is turned all the way. Cold mornings are the worst, and it quiets down some after driving.",
"frustrated|phone call|stranger|Stuck on hold and transferred around|I have been transferred four times and I have told the same story to four different people. I am not mad at you, but I need somebody to stay on this call until it is handled, because I cannot spend my whole afternoon on hold.",
"excited|teaching|my kid|Your kid figures something out|Yes! That is exactly it. You did not guess, you looked at it, you thought about it, and you figured it out yourself. Remember how that felt, because that is what learning something hard is supposed to feel like when it clicks.",
"tired|cooking|family|Cooking when you are worn out|I am making the easy dinner tonight. Nothing fancy, nothing that takes six pans and an hour of standing here. We are still eating good, I am just not putting on a show about it, and whoever complains can wash the dishes.",
"joking|money and work|friend|Joking about being broke and building anyway|I have big plans and a small budget, which is pretty much my whole life story. The good news is I have gotten really good at building things out of what is already sitting in the room. Necessity is a strict teacher.",
"normal|questions|anyone|Asking how something works|Walk me through it one more time, but slower. When I press this, what happens first, and where does the file go after that? I am not asking to be difficult. If I understand the order, I can fix it myself next time.",
"friendly|everyday|stranger|Thanking somebody who helped you|Hey, thank you. You did not have to stop and help me, and I know you had somewhere to be. I appreciate it more than you know. If I ever see you stuck somewhere, you will not be stuck long, I promise you that.",
"serious|bad news|family|Money is tighter than planned|We need to talk about money, and I need us to be honest instead of hopeful. This month is tight. Rent and food come first, the other bills get what is left, and anything extra waits until the next check actually lands.",
"normal|instructions|my kid|Morning routine instructions|Alright, shoes by the door, bag packed tonight instead of tomorrow morning, and your folder goes in the front pocket where you can find it. If we do it now, the morning is easy. If we wait, everybody is running and nobody is happy.",
"normal|selling|customer|Talking about quality|I could make it cheaper, but I would have to make it worse, and I am not putting my name on worse. This one is built to be used every day by real people who are busy and not thinking about being gentle with it.",
"friendly|apologizing|friend|Sorry for forgetting something|I forgot, plain and simple. It was not that it did not matter to me, because it did. I let too many things pile up in my head and yours fell out. I am writing it down this time, and I will make it up to you.",
"serious|building|anyone|Security and being careful with data|Your files stay on your computer. That was the rule from the first day I started building this. No account you have to make, nothing sent anywhere behind your back, and if it ever needs the internet, it asks you first, out loud.",
"normal|explaining|anyone|Names and places said clearly|Let me spell that clearly for you, letter by letter, and then I will give you the street, the town, and the zip code. If you are mailing it, read the whole address back to me so we know it is going to the right place the first time.",
"excited|building|friend|A test passes after a long fight|All of them passed. Every single test, including the one that has been failing since Tuesday. I ran it twice because I did not believe it the first time. We are actually done with this part, and I can finally move on.",
"tired|everyday|anyone|Needing sleep|I need sleep more than I need to be right about anything tonight. Whatever it is, it can wait until I have had a few hours with my eyes closed. I will be a better person to talk to in the morning, I promise.",
"joking|teaching|friend|Teaching with some humor|The computer is not judging you. It does not care how many times you click the wrong thing. I might laugh a little, but the computer is completely fine with it, so relax and try it again. Undo is right there if we need it.",
"normal|family|my kid|Bedtime talk|Alright, lights out in five minutes. You had a good day, I am proud of how you handled yourself, and tomorrow we will figure out tomorrow. I love you. Sleep good, and if you need me in the night, you come get me.",
"serious|questions|customer|Making sure a deal is real|Send me that in writing and we have a deal. I am not saying I do not trust you. I am saying memories change and paper does not. The price, the date, and what you get, all in one message, and I start tomorrow.",
"normal|cooking|family|Tasting and adjusting food|It needs salt, but not much, and a little acid at the end to wake it up. Taste it before you add anything else. Cooking is mostly paying attention and fixing small things while they are still small enough to fix.",
]
_PACKS[5] = [
"normal|explaining|anyone|Sound coverage in plain talk about a workshop|The shop has shelves along the back wall, a bench by the window, and boxes of screws, hinges, wire, and sandpaper. I keep the sharp tools up high, the heavy things down low, and the floor clear enough that nobody trips walking through.",
"friendly|everyday|friend|Catching up after a long time|It has been way too long. Last time I saw you, we were both in a completely different place. Sit down, tell me everything, and do not give me the short version. I have time today and I actually want to hear it.",
"serious|family|family|Setting a boundary calmly|I am not raising my voice and I am not trying to win. I am telling you where the line is so we do not keep having the same fight. This part is not up for debate, and everything else we can talk through.",
"excited|everyday|my dog|Your dog does something great|Did you see that? You are something else. Come here, good boy. I do not know where you learned that, but you just made my whole day better, and yes, you are getting a treat for that one.",
"frustrated|building|anyone|A file is missing|The file was here yesterday. I know it was here because I opened it, I changed it, and I saved it. Now the folder is empty and nobody touched anything. Somebody touched something, and I am going to find out what happened.",
"tired|phone call|friend|A late call when you are half asleep|Hey. No, I am awake, I am just not all the way awake. Say that again slower. If it can wait until morning I will handle it first thing, and if it cannot wait, tell me now and I will get up.",
"joking|cars|friend|Joking about an old truck|That truck has three hundred thousand miles, a door that only opens from the inside, and it starts every single morning. New trucks have screens bigger than my television and they still end up on the side of the road.",
"normal|questions|customer|Asking about how a business runs|Show me how a normal day goes here. Where does an order come in, who touches it next, and where do things usually get stuck? If I build for the day you wish you had, it will not help the day you actually have.",
"normal|teaching|anyone|Teaching the basics first|We are starting with the boring part on purpose. Everybody wants the advanced tricks on day one, and then they fall apart the first time something simple goes wrong. Get the basics solid and the rest of it gets easier than you think.",
"friendly|selling|customer|Following up without being pushy|No pressure at all. I sent the details over so you can look when you have a quiet minute. If it fits, great, we will set a date. If it does not, tell me that too, and I will not keep bothering you about it.",
"serious|bad news|friend|Delivering hard news gently|Sit down for a second, alright? I got a call a little while ago and it is not good news. I am going to tell you exactly what they told me, and then I am going to stay right here as long as you need.",
"normal|instructions|anyone|How to install something by clicking|Double click the installer and give it a minute. A window will open and tell you what it is doing. When it says it is finished, close it and look in your menu. The program will be there with its own icon, ready to open.",
"normal|apologizing|my kid|Apologizing to your kid|I owe you an apology. I was frustrated about grown up stuff and I was short with you, and you did not do anything to deserve that. I am sorry. You are a good kid and I love you, even on my hard days.",
"serious|money and work|anyone|What the work is really for|I am not building all of this just to stay busy. I want work I am proud of, tools that actually help people, and something finished at the end of it. Every project is a step toward that, even the small ones.",
"friendly|cooking|friend|Feeding people|Sit down and eat, there is plenty. I made too much on purpose because somebody always shows up hungry and pretends they are not. Grab a plate, get what you want, and if you like it I will tell you how I made it.",
"normal|cars|friend|Planning a repair|We do the simple checks first. Fluids, belts, hoses, and a good look with a flashlight. If all of that is fine, then we talk about parts. I am not throwing money at a guess when an hour of looking can tell us.",
"excited|building|anyone|A new idea at midnight|I was supposed to be asleep an hour ago, but this idea will not leave me alone. If the pieces can talk to each other, the whole thing gets smarter without getting bigger. I am writing it all down before I lose it.",
"tired|building|anyone|Eyes tired from the screen|My eyes are done. I have been reading small text since this morning and everything is starting to blur together. I am going to walk the dog, drink some water, and look at something that is not a screen for a while.",
"joking|family|family|Family joking around the table|Whoever cooked this deserves a raise, and I say that as the person who cooked it. No, I am kidding, mostly. Eat up, there is more on the stove, and somebody tell me something funny that happened this week.",
"normal|explaining|anyone|Numbers in everyday speech|There are twelve in a dozen, sixty minutes in an hour, and three hundred sixty five days in a year, except when there are three hundred sixty six. The drive takes about forty five minutes if traffic on Route One behaves itself.",
"serious|phone call|stranger|Calling about an appointment|I am calling to move my appointment on the ninth. Something came up that I cannot change. What do you have the following week, preferably in the morning? I would rather come early than sit in a waiting room all afternoon.",
"normal|family|my kid|Talking about school|Tell me what you are learning right now, the real version, not the fine version. What is easy, what is boring, and what is the thing you wish the teacher would slow down on? We can work on that one together here.",
]
_PACKS[6] = [
"normal|building|anyone|Why you build your own tools|Every time I needed a tool, it either cost too much or it did half the job and wanted a subscription for the rest. So I started building my own. It takes longer, but at the end it is mine and it fits.",
"friendly|questions|friend|Checking on a friend|How are you really doing? And I do not mean the answer you give everybody at the store. You have been quiet lately, and quiet from you usually means something is sitting on your chest. Talk to me, I have got time.",
"serious|teaching|anyone|A hard lesson about work|Nobody is coming to save the project. That sounds harsh, but it is the most useful thing I ever learned. Once you stop waiting for the perfect time, the perfect computer, or permission, you start making real progress with what you have.",
"excited|money and work|friend|A bigger opportunity|They did not just like the first one, they asked what else I can build. That is a whole different conversation. One job is money, but that question right there, that is a door opening, and I plan on walking through it.",
"frustrated|everyday|anyone|Things breaking at the worst time|Of course it breaks today. Not last week when I had time, not tomorrow when it would not matter. Today, an hour before I need it. Alright. Deep breath. Let me see what actually happened before I get mad at the whole world.",
"tired|family|my kid|Tired but still present|I am tired tonight, buddy, but I am here. We can read one chapter, or you can tell me about your game, whatever you want. Just know if my eyes close for a second, it is not because I do not care.",
"joking|building|friend|Naming things badly|I have files called final, final two, really final, and final use this one. Somewhere in there is the actual final version, and finding it is now a whole separate project. Future me is going to be so mad at present me.",
"normal|phone call|customer|Confirming a plan on the phone|Let me read it back so we know we agree. I start Monday, you see the first version Thursday, and we talk Friday morning about changes. If that sounds right to you, I will send it in a message when we hang up.",
"normal|explaining|anyone|Weather and seasons|The weather here cannot make up its mind. Monday you need a coat, Wednesday you are in a short sleeve shirt, and by the weekend the wind off the water cuts right through you. I check the sky more than I check the forecast.",
"friendly|everyday|stranger|Holding a door, being decent|I have got the door, go ahead. Take your time, there is no rush. That box looks heavy, do you want a hand getting it to your car? It is no trouble at all, I am headed that way anyway.",
"serious|bad news|anyone|Taking bad news on the chin|Alright. I do not like it, I did not plan for it, but it is what it is and sitting here mad about it does not change one thing. Give me the facts, all of them, and I will figure out the next move.",
"normal|instructions|friend|How to take a good photo of a problem|Take the picture in good light and get close enough that I can read the words on the screen. Then take one more from further back so I can see the whole thing. Send both, and do not crop anything out.",
"normal|selling|customer|Talking about support after the sale|When you buy something from me, you are not on your own after. If it breaks, if it confuses you, if your new employee needs it explained, you call me. I would rather spend ten minutes helping than have you quietly stop using it.",
"friendly|apologizing|family|Small apology, quickly|You are right, that was my fault. I moved it and forgot to tell you, and then I acted like you lost it. Sorry about that. It is in the top drawer, and I will stop reorganizing things without saying anything.",
"serious|cars|friend|Safety before speed|We are not driving it like that. I do not care how close it is or how slow we go. Brakes are not a suggestion. We fix it here, or it goes on a trailer, but nobody I care about rides in it today.",
"normal|cooking|anyone|Breakfast talk|Breakfast does not have to be complicated. Eggs, toast, something with a little salt and pepper, and coffee strong enough to count. The important part is sitting down for ten minutes before the day starts pulling everybody in different directions.",
"excited|family|family|Good news for the whole house|Everybody come here for a second, I have good news and I want to say it once with all of you in the room. It worked out. The thing we have been waiting on, worrying about, and praying over, it finally worked out.",
"tired|money and work|anyone|Working tired but working|Some days the work gets the best of me and some days it just gets what is left. Today it got what was left, but I still showed up and moved it forward. That counts. Not every day has to be a great day to matter.",
"joking|questions|friend|A funny question|Serious question. If the dog could talk for one day, what is the first thing he would complain about? Because I already know my dog has a list, and I am pretty sure the couch situation and dinner time are both on it.",
"normal|explaining|anyone|How you organize projects|Every project gets its own folder, its own notes, and a plain sentence at the top saying what it is for. When I come back three weeks later, I do not have to remember what I was thinking. Past me already wrote it down.",
"serious|family|my kid|A promise to your kid|I am building something real for us, and some days it is slow, but I have not stopped and I am not going to. You deserve a parent who finishes what they start, and that is exactly who I am working to be.",
"normal|everyday|anyone|Closing out a day|That is enough for today. The work is saved, the dog is fed, the kitchen is clean enough, and tomorrow can have whatever is left on the list. I did what I could with today, and I am at peace with that.",
]

# --- How I Talk: unscripted. valence | mood | context | person | moment
_RESPONSES = [
"positive|friendly|family|my kid|Your kid walks in and you have not seen them for a while",
"positive|friendly|everyday|friend|Somebody thanks you for something you did for them",
"positive|friendly|family|my kid|You are proud of your kid and you are telling them so",
"positive|joking|everyday|friend|A friend is joking around with you and you are giving it right back",
"neutral|serious|bad news|friend|Somebody gives you bad news and you are taking it in",
"neutral|serious|everyday|stranger|Somebody is wasting your time and you are ending it politely",
"neutral|friendly|everyday|friend|A friend asks you for help",
"neutral|friendly|everyday|anyone|You are greeting somebody you are glad to see",
"neutral|normal|everyday|anyone|You are saying goodbye at the end of a visit",
"neutral|normal|everyday|friend|You agree with what somebody just said",
"neutral|serious|everyday|friend|You disagree with somebody, without starting a fight",
"neutral|friendly|everyday|family|You are comforting somebody who is upset",
"neutral|serious|teaching|friend|You are correcting somebody who got it wrong",
"neutral|normal|phone call|stranger|Your phone rings and you answer it",
"neutral|friendly|everyday|my dog|You are talking to your dog, just the two of you",
"neutral|friendly|money and work|customer|A customer walks up and you greet them",
"neutral|normal|family|family|You are talking with family around the table",
"neutral|normal|questions|stranger|Somebody asks you a question you do not know the answer to",
"neutral|normal|explaining|friend|A friend asks what you are building and you explain it your way",
"neutral|tired|everyday|family|You are tired and somebody asks you for one more thing",
"neutral|normal|everyday|my kid|Your kid asks you why, for about the fifth time, and you answer them",
"neutral|serious|money and work|customer|A customer asks what something costs",
"neutral|normal|cooking|family|You are cooking and talking while you work",
"neutral|normal|building|anyone|You are thinking through a problem out loud while you work",
]
# Big life moments for OTHER people. Generic person-types only, never a
# real named person unless the user adds that person themselves in the app.
_LIFE_MOMENTS = [
"positive|excited|everyday|best friend|Your best friend just got married and you are congratulating them",
"positive|excited|everyday|best friend|Your best friend just got engaged and told you first",
"positive|friendly|family|friend|A friend just had a baby",
"positive|excited|money and work|friend|Somebody got the job they really wanted",
"positive|friendly|everyday|family|Somebody got the house they wanted",
"positive|friendly|cars|friend|Somebody got the car they had been saving for",
"positive|excited|teaching|family|Somebody in the family just graduated",
"positive|serious|everyday|friend|Somebody got clean and sober, or got through something hard, and you are telling them what that means to you",
"positive|friendly|everyday|family|It is somebody's birthday and you are saying it your way",
"positive|friendly|everyday|best friend|Your best friend calls with good news out of nowhere",
"negative|serious|bad news|friend|Somebody lost somebody they love and you are comforting them",
"negative|serious|bad news|family|Somebody got hurt or sick and you are talking with them",
"negative|normal|bad news|friend|A friend is going through a breakup",
"negative|serious|money and work|friend|Somebody lost a job they were counting on",
"neutral|serious|questions|friend|Somebody asks you for advice at a big moment in their life",
"neutral|normal|questions|family|Somebody younger asks you what you wish you had known",
]
# Instant reactions. Acting only - the GUI says so in plain words.
_REACTIONS = [
"negative|frustrated|reaction|anyone|You just stubbed your toe (act it, do not actually hurt yourself)",
"negative|frustrated|reaction|anyone|You just hit your funny bone (act it, do not actually hurt yourself)",
"negative|frustrated|reaction|anyone|You dropped something and it broke",
"negative|frustrated|reaction|anyone|You touched something hot (act it, do not actually hurt yourself)",
"negative|normal|reaction|anyone|Something startled you",
"negative|frustrated|reaction|anyone|Something broke right when you needed it",
"negative|joking|reaction|friend|You just heard something really stupid",
"negative|frustrated|reaction|anyone|You just realized you forgot something important",
"neutral|tired|reaction|anyone|You sigh at the end of a long day",
"neutral|tired|reaction|anyone|You groan getting up after sitting too long",
"neutral|normal|reaction|anyone|You are thinking out loud, working something out",
"positive|excited|reaction|anyone|Something you built finally works",
"positive|excited|reaction|my kid|Your kid just did something you are proud of",
"positive|friendly|reaction|friend|Somebody you missed just showed up",
"positive|excited|reaction|customer|You just got paid for your work",
"positive|friendly|reaction|customer|A customer loves what you made for them",
"positive|joking|reaction|my dog|Your dog just did something funny",
"positive|friendly|reaction|anyone|You taste food you cooked and you nailed it",
"positive|normal|reaction|anyone|Relief: the thing you were worrying about turned out fine",
]
# Sequences: (sequence_id, valence, context, person, [(mood, moment) x3])
# Level 1/2/3 captures how wording and voice change, both ways.
_SEQUENCES = [
 ("kid-kicking", "negative", "family", "my kid", [
   ("joking", "Your kid kicks you while you are playing, first time. You tell them to stop (acting only)"),
   ("normal", "Your kid kicks you a second time after you already told them to stop (acting only)"),
   ("serious", "Your kid kicks you a third time after you told them to stop. Firm parent voice (acting only)")]),
 ("interrupted", "negative", "everyday", "friend", [
   ("normal", "Somebody interrupts you while you are talking, first time"),
   ("frustrated", "The same person interrupts you a second time"),
   ("serious", "They interrupt you a third time after you asked them to let you finish")]),
 ("tool-failing", "negative", "building", "anyone", [
   ("normal", "A tool or program fails on you, first time"),
   ("frustrated", "The same tool or program fails a second time"),
   ("frustrated", "It fails a third time, right when you need it done")]),
 ("not-listening", "negative", "explaining", "friend", [
   ("normal", "You explain something to somebody, first time"),
   ("normal", "They did not listen, so you explain it a second time"),
   ("serious", "They still did not listen after you explained it twice")]),
 ("dog-not-listening", "negative", "everyday", "my dog", [
   ("friendly", "You call your dog and they do not listen, first time"),
   ("normal", "You call your dog a second time and they still do not listen"),
   ("serious", "Your dog is still not listening the third time")]),
 ("winning", "positive", "reaction", "anyone", [
   ("friendly", "A small win: something little went your way today"),
   ("excited", "Real good news: the thing you were hoping for came through"),
   ("excited", "You just won the lottery. Life-changing money. How do you respond?")]),
 ("laughing", "positive", "reaction", "friend", [
   ("joking", "Something a little bit funny"),
   ("joking", "Something really funny"),
   ("joking", "You are losing it laughing and can barely get words out")]),
 ("built-it", "positive", "building", "anyone", [
   ("normal", "A small piece of what you are building works"),
   ("excited", "The main part works after days of fighting it"),
   ("excited", "The whole thing is finished and somebody else is using it and it works")]),
]


def _scene(pack, i, row):
    mood, context, person, situation, line = row.split("|", 4)
    return {"id": f"p{pack}-{i:02d}", "kind": "scene", "pack": pack,
            "mood": mood, "context": context, "category": context,
            "person": person, "situation": situation, "line": line,
            "transcript": line, "valence": "", "trigger": "",
            "sequence_id": "", "level": None}


def _prompt(pid, kind, row, sequence_id="", level=None):
    valence, mood, context, person, moment = row.split("|", 4)
    return {"id": pid, "kind": kind, "pack": 0, "mood": mood,
            "context": context, "category": context, "person": person,
            "situation": moment, "line": "", "transcript": "",
            "valence": valence, "trigger": moment,
            "sequence_id": sequence_id, "level": level}


def all_scenes():
    out = []
    for pack in sorted(_PACKS):
        out += [_scene(pack, i + 1, r) for i, r in enumerate(_PACKS[pack])]
    return out


def all_prompts():
    """Unscripted How I Talk prompts: responses, life moments, instant
    reactions, and grouped level 1/2/3 sequences (positive and negative)."""
    out = [_prompt(f"talk-{i+1:02d}", "response", r)
           for i, r in enumerate(_RESPONSES)]
    out += [_prompt(f"life-{i+1:02d}", "response", r)
            for i, r in enumerate(_LIFE_MOMENTS)]
    out += [_prompt(f"react-{i+1:02d}", "reaction", r)
            for i, r in enumerate(_REACTIONS)]
    for sid, valence, context, person, levels in _SEQUENCES:
        for n, (mood, moment) in enumerate(levels, 1):
            out.append(_prompt(f"{sid}-{n}", "reaction",
                               f"{valence}|{mood}|{context}|{person}|{moment}",
                               sequence_id=sid, level=n))
    return out


def estimated_minutes(scenes=None):
    scenes = all_scenes() if scenes is None else scenes
    return sum(len(s["line"].split()) for s in scenes) / WORDS_PER_MINUTE


def prompt_balance():
    counts = {"positive": 0, "neutral": 0, "negative": 0}
    for p in all_prompts():
        counts[p["valence"]] += 1
    return counts
