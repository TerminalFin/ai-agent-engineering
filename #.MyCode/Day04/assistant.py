import os

from dotenv import load_dotenv
from openai import OpenAI
from tool_manager import execute_tool

# Load configuration
load_dotenv()

# Create AI client
client = OpenAI(
    base_url=os.getenv("BASE_URL"),
    api_key=os.getenv("API_KEY")
)

print("=" * 40)
print("      My AI Assistant")
print("=" * 40)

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

    
