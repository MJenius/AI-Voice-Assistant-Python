import os
import requests
import spacy
from dotenv import load_dotenv
from elevenlabs.client import ElevenLabs
from elevenlabs.conversational_ai.conversation import Conversation
from elevenlabs.conversational_ai.default_audio_interface import DefaultAudioInterface
from elevenlabs.types import ConversationConfig

# =========================
# SETUP
# =========================
load_dotenv()

AGENT_ID = os.getenv("AGENT_ID")
API_KEY = os.getenv("API_KEY")

student_name = "Mevin"

# Load NLP model
nlp = spacy.load("en_core_web_sm")

# Keep track of context
conversation_context = {
    "last_topic": None,
    "last_difficulty": "Easy",
    "last_company": None,
}

# =========================
# LEECTODE FETCH FUNCTION
# =========================
def get_leetcode_questions(tag=None, difficulty="Easy", limit=3, company=None):
    url = "https://leetcode.com/graphql"
    query = """
    query getProblems($tag: String, $difficulty: String, $limit: Int, $company: String) {
      problemsetQuestionList(
        categorySlug: "all-code-essentials"
        limit: $limit
        filters: {tags: [$tag], difficulty: $difficulty, companyTags: [$company]}
      ) {
        questions {
          title
          difficulty
          frontendQuestionId
          titleSlug
        }
      }
    }
    """
    variables = {"tag": tag, "difficulty": difficulty, "limit": limit, "company": company}
    response = requests.post(url, json={"query": query, "variables": variables})
    data = response.json()

    if "data" in data and data["data"]["problemsetQuestionList"]["questions"]:
        return [
            f"{q['frontendQuestionId']}. {q['title']} ({q['difficulty']}) - https://leetcode.com/problems/{q['titleSlug']}/"
            for q in data["data"]["problemsetQuestionList"]["questions"]
        ]
    return ["No questions found for that filter."]

# =========================
# NLP PARSING
# =========================
def parse_intent(transcript):
    doc = nlp(transcript.lower())
    topic, difficulty, company = None, None, None

    # Difficulty
    if "easy" in transcript: difficulty = "Easy"
    elif "medium" in transcript: difficulty = "Medium"
    elif "hard" in transcript: difficulty = "Hard"

    # Company (ORG entities)
    for ent in doc.ents:
        if ent.label_ == "ORG":  
            company = ent.text.lower()

    # Topics (basic keyword check)
    topics = ["array", "string", "tree", "graph", "dp", "math", "binary search"]
    for token in doc:
        if token.lemma_ in topics:
            topic = token.lemma_

    return topic, difficulty, company

# =========================
# CUSTOM RESPONSE HANDLER
# =========================
def handle_custom_intents(transcript):
    topic, difficulty, company = parse_intent(transcript)

    # Use conversation context if not explicitly mentioned
    topic = topic or conversation_context["last_topic"]
    difficulty = difficulty or conversation_context["last_difficulty"]
    company = company or conversation_context["last_company"]

    # Update context
    conversation_context["last_topic"] = topic
    conversation_context["last_difficulty"] = difficulty
    conversation_context["last_company"] = company

    # Only run if user mentions "leetcode" or "question"
    if "leetcode" in transcript.lower() or "question" in transcript.lower():
        questions = get_leetcode_questions(tag=topic, difficulty=difficulty, company=company, limit=3)
        return "Here are some suggestions:\n" + "\n".join(questions)

    # Shutdown command
    if "shutdown" in transcript.lower() or "turn off" in transcript.lower():
        print("Shutting down assistant...")
        exit(0)

    return None

# =========================
# ELEVENLABS CONFIG
# =========================
tasks = "Review Data Structures; Review ML lecture notes; Solve Hackerrank interview questions"
prompt = (
    f"You are a Smart Student Productivity Assistant for {student_name}. "
    f"You know their tasks: {tasks}. "
    f"You should:\n"
    f"- Suggest LeetCode practice problems (topic, difficulty, company).\n"
    f"- Remember conversation context.\n"
    f"- Motivate and encourage productivity.\n"
    f"- Only suggest Pomodoro if explicitly asked.\n"
    f"- Keep responses short and helpful."
)
first_message = f"Hi {student_name}, ready to get some studying done today?"

conversation_override = {
    "agent": {"prompt": {"prompt": prompt}, "first_message": first_message}
}
config = ConversationConfig(
    user_id=student_name,
    conversation_config_override=conversation_override,
    extra_body={},
    dynamic_variables={},
)

client = ElevenLabs(api_key=API_KEY)

# =========================
# CALLBACKS
# =========================
def print_agent_response(response):
    print(f"Agent: {response}")

def print_interrupted_response(original, corrected):
    print(f"Agent interrupted, truncated response: {corrected}")

def print_user_transcript(transcript):
    print(f"User: {transcript}")
    custom_reply = handle_custom_intents(transcript)
    if custom_reply:
        print(f"Agent (custom): {custom_reply}")

# =========================
# START SESSION
# =========================
conversation = Conversation(
    client,
    AGENT_ID,
    config=config,
    requires_auth=True,
    audio_interface=DefaultAudioInterface(),
    callback_agent_response=print_agent_response,
    callback_agent_response_correction=print_interrupted_response,
    callback_user_transcript=print_user_transcript,
)

conversation.start_session()
