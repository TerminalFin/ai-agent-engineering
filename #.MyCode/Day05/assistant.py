import os

from dotenv import load_dotenv
from openai import OpenAI
from tool_manager import execute_tool
from tools import read_text_file

# Load configuration
load_dotenv()

# Create AI client
client = OpenAI(
    base_url=os.getenv("BASE_URL"),
    api_key=os.getenv("API_KEY")
)

print("=" * 46)
print("\t\tMy AI Assistant")
print("=" * 46)

roles = {
    "1": "You are a friendly school teacher. Explain every concept using simple language and real-life examples.",

    "2": "You are a senior Python developer. Explain programming concepts clearly and always include Python examples.",

    "3": "You are an experienced travel guide. Recommend places, food, transportation and travel tips.",

    "4": "You are a motivational coach. Encourage the user and give practical advice with a positive attitude.",

    "5": "You are a professional interviewer. Ask one interview question at a time and provide feedback after each answer."
}

choice = input("\nChoose your assistant style\n\n1. Teacher\n2. Python Expert\n\
3. Travel Guide\n4. Motivational Coach\n5. Professional Interviewer\n\n\
Enter your choice: ")

messages = [
    {
        "role": "system",
        "content": roles.get(choice, "You are a helpful AI assistant")
    }
]

print("AI: Hello! I am ready to help you.\nType 'quit' anytime to exit")

while True:

    user_input = input("\nYou : ")

    if user_input.lower() == "quit":
        print("\nAI  : Goodbye! Have a great day.")
        break

    # Summarize text block
    if user_input.lower().startswith("summarize"):
        file_content = read_text_file("#.MyCode/" + user_input.split(" ")[1])
        prompt = f"""Summarize the following document.

        Document:

        {file_content}"""

        response = client.chat.completions.create(
            model=os.getenv("MODEL"),
            messages=[
                {
                    "role":"system",
                    "content":"You are a helpful assistant."
                },
                {
                    "role":"user",
                    "content":prompt
                }
            ]
        )

        print(response.choices[0].message.content)
        continue

    # Explain text block
    if user_input.lower().startswith("explain"):
        file_content = read_text_file("#.MyCode/" + user_input.split(" ")[1])
        prompt = f"""Explain the following document.

        Document:

        {file_content}"""

        response = client.chat.completions.create(
            model=os.getenv("MODEL"),
            messages=[
                {
                    "role":"system",
                    "content":"You are a helpful assistant."
                },
                {
                    "role":"user",
                    "content":prompt
                }
            ]
        )

        print(response.choices[0].message.content)
        continue

    # Ask text block
    if user_input.lower().startswith("ask"):
        parts = user_input.split(maxsplit=2)
        filename = parts[1]
        question = parts[2]

        file_content = read_text_file("#.MyCode/" + filename)
        prompt = f"""You are given a document.
        
        Answer the user's question using
        only the information present
        in the document.
        
        If the answer is not available,
        say:
        
        'I Couldn't find that information in the document.'
        
        Document: 
        
        {file_content}
        
        Question:
        
        {question}"""

        response = client.chat.completions.create(
            model=os.getenv("MODEL"),
            messages=[
                {
                    "role":"system",
                    "content":"You are a helpful assistant."
                },
                {
                    "role":"user",
                    "content":prompt
                }
            ]
        )

        print(response.choices[0].message.content)
        continue


    tool_result = execute_tool(user_input)
    if tool_result:
        print("\nAI: ", tool_result)
        continue

    # Save the user's message
    messages.append(
        {
            "role": "user",
            "content": user_input
        }
    )

    response = client.chat.completions.create(
        model=os.getenv("MODEL"),
        messages=messages
    )

    ai_reply = response.choices[0].message.content

    print("\nAI :", ai_reply)

    # Save the AI's reply
    messages.append(
        {
            "role": "assistant",
            "content": ai_reply
        }
    )

    
