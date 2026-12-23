
from app.services.llm_service import generate_json_response

try:
    response = generate_json_response(
        "You are a helpful assistant. Return valid JSON only.",
        'Write a short greeting. Return JSON with one field: "message".'
    )

    print("ImpelAI connection successful!")
    print("Response:", response)

except Exception as error:
    print("ImpelAI connection failed.")
    print("Error type:", type(error).__name__)
    print("Error:", str(error))
