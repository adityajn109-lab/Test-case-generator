import json
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel
from autogen_agentchat.agents import AssistantAgent
from autogen_agentchat.messages import TextMessage
from autogen_core import CancellationToken
from Model.AzureOpenAIModel import model_client

app = FastAPI()

# Serve static files and templates
templates = Jinja2Templates(directory="templates")

class TestCaseRequest(BaseModel):
    user_story: str
    acceptance_criteria: str

@app.get("/", response_class=HTMLResponse)
async def home(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})

@app.post("/generate-testcases")
async def generate_testcases(request: TestCaseRequest):
    agent = AssistantAgent(
        name="bva_agent",
        model_client=model_client,
        system_message="""
        You are a software testing assistant. Given a user story and acceptance criteria, generate boundary value test cases.
        Include minimum, maximum, just below minimum, just above maximum, and just above minimum values.
        For each test case, provide:
        - TestCaseID
        - Description
        - Steps
        - TestData
        - ExpectedResult
        Return the output in JSON format.
        """
    )

    prompt = f"User Story: {request.user_story}\nAcceptance Criteria: {request.acceptance_criteria}"
    response = await agent.on_messages(
        messages=[TextMessage(content=prompt, source="user")],
        cancellation_token=CancellationToken()
    )

    return {"test_cases": response.chat_message.content}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8002)