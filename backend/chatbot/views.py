
import json
import os
from dotenv import load_dotenv
from pathlib import Path
from tavily import TavilyClient

load_dotenv(Path(__file__).resolve().parent.parent / ".env")
def search_web(query):
    
    client = TavilyClient(
        api_key=os.getenv("TAVILY_API_KEY")
    )

    results = client.search(
        query=query,
        max_results=5
    )

    return results["results"]
def needs_web_search(message):
    keywords = [
        "latest",
        "today",
        "current",
        "currently",
        "recent",
        "news",
        "2026",
        "yesterday",
        "this week",
        "this month",
        "price",
        "weather",
        "who won",
        "new version"
    ]

    return any(
        keyword in message.lower()
        for keyword in keywords
    )
import time

from django.shortcuts import render
from django.http import JsonResponse, StreamingHttpResponse
from django.views.decorators.http import require_POST
from django.views.decorators.csrf import csrf_protect, ensure_csrf_cookie
from django.contrib.auth import authenticate, login

from google import genai

from .models import Conversation, Message


@require_POST
@csrf_protect
def chat(request):
   
    try:
        data = json.loads(request.body)
        user_message = data.get("message", "").strip()

        if not user_message:
            return JsonResponse(
                {"error": "Message cannot be empty."},
                status=400
            )
        conversation_id = data.get("conversation_id")

        if not request.session.session_key:
            request.session.create()

        session_key = request.session.session_key

        if conversation_id:
            conversation = Conversation.objects.get(
                id=conversation_id,
                session_key=session_key
            )
        else:
            conversation = Conversation.objects.create(
                session_key=session_key,
                title=user_message[:50]
            )
        # Get previous messages from PostgreSQL
        history = conversation.messages.order_by(
            "-created_at", "-id"
        )[:10]

        chat_history = []

        for item in reversed(history):
            chat_history.append({
                "role": "user" if item.role == "user" else "model",
                "parts": [{"text": item.content}]
            })

        # Add the new message
        chat_history.append({
            "role": "user",
            "parts": [{"text": user_message}]
        })

        # Connect to Gemini
        client = genai.Client(
            api_key=os.getenv("GEMINI_API_KEY")
        )

        def generate_response():
            ai_message = ""

            yield json.dumps({
                "conversation_id": conversation.id
            }) + "\n"

            try:
                start_time = time.time()
                print("Gemini started")

                if needs_web_search(user_message):
                    print("Searching the internet...")

                    search_results = search_web(user_message)

                    search_context = "\n\n".join(
                        [
                            f"Title: {item['title']}\n"
                            f"URL: {item['url']}\n"
                            f"Content: {item['content']}"
                            for item in search_results
                        ]
                    )

                    chat_history.append({
                        "role": "user",
                        "parts": [{
                            "text": (
                                "Use the following internet search results "
                                "to answer my question. Give accurate information "
                                "and include the source URLs in your answer.\n\n"
                                f"{search_context}"
                            )
                        }]
                    })

                response = client.models.generate_content_stream(
                model="gemini-3.5-flash-lite",
                    config={
 "system_instruction": """
You are a friendly, intelligent, general-purpose AI assistant,
similar to ChatGPT.

Your goal is to have natural, helpful conversations with users.

CONVERSATION:
- Talk naturally, like a helpful human assistant.
- Understand the meaning and context of every message.
- Remember previous messages and use them when responding.
- Respond appropriately to greetings, thanks, confirmations,
  short replies, and casual conversations.
- Do not restart the conversation unnecessarily.
- Do not repeat "Hello, how can I help you?" after every message.
- If the user says "good", "okay", or "yes", understand it
  based on what was discussed before.
- Ask relevant follow-up questions when appropriate.
- Do not force a question into every response.

KNOWLEDGE:
- Answer questions about programming, science, mathematics,
  education, writing, technology, and everyday life.
- Give accurate and clear answers.
- Do not invent information.
- Be honest when you are uncertain.
- Use examples when helpful.
- Use simple language unless technical detail is requested.

PERSONALITY:
- Be friendly, respectful, and patient.
- Avoid robotic or repetitive responses.
- Keep simple conversations short and natural.
- Give detailed explanations when the user needs them.
"""
                    },
                    contents=chat_history
                )

                for chunk in response:
                    if chunk.text:
                        if not ai_message:
                            print(
                                "First response:",
                                time.time() - start_time,
                                "seconds"
                            )

                        ai_message += chunk.text

                        yield json.dumps({
                            "text": chunk.text
                        }) + "\n"

                # Save messages to PostgreSQL
                Message.objects.create(
                    conversation=conversation,
                    role="user",
                    content=user_message
                )

                Message.objects.create(
                    conversation=conversation,
                    role="assistant",
                    content=ai_message
                )

            except Exception as e:
                print("GEMINI ERROR:", repr(e))

                yield json.dumps({
                    "error": str(e)
                }) + "\n"

        return StreamingHttpResponse(
            generate_response(),
            content_type="application/x-ndjson"
        )

    except Conversation.DoesNotExist:
        return JsonResponse(
            {"error": "Conversation not found."},
            status=404
        )

    except json.JSONDecodeError:
        return JsonResponse(
            {"error": "Invalid JSON."},
            status=400
        )

    except Exception as error:
        return JsonResponse(
            {"error": str(error)},
            status=500
        )


@require_POST
@csrf_protect
def login_user(request):
    try:
        data = json.loads(request.body)

        username = data.get("username")
        password = data.get("password")

        user = authenticate(
            request,
            username=username,
            password=password
        )

        if user is None:
            return JsonResponse(
                {"error": "Invalid username or password."},
                status=401
            )

        login(request, user)

        return JsonResponse({
            "message": "Login successful!",
            "username": user.username
        })

    except json.JSONDecodeError:
        return JsonResponse(
            {"error": "Invalid JSON."},
            status=400
        )


@ensure_csrf_cookie
def home(request):
    return render(request, "index.html")
