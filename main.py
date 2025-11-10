import json
import io
import pandas as pd
from fastapi import FastAPI, Request, Form
from fastapi.responses import HTMLResponse, StreamingResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel
from autogen_agentchat.agents import AssistantAgent
from autogen_agentchat.messages import TextMessage
from autogen_core import CancellationToken
from Model.AzureOpenAIModel import model_client

app = FastAPI()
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
        Return the output in pure JSON format without markdown or extra text.
        """
    )

    prompt = f"User Story: {request.user_story}\nAcceptance Criteria: {request.acceptance_criteria}"
    response = await agent.on_messages(
        messages=[TextMessage(content=prompt, source="user")],
        cancellation_token=CancellationToken()
    )

    raw_content = response.chat_message.content.strip()
    print("DEBUG: Raw model output:", raw_content)  # Debug log

    # Remove markdown fences if present
    if raw_content.startswith("```"):
        raw_content = raw_content.split("```")[-2].replace("json", "").strip()

    try:
        test_cases = json.loads(raw_content)
    except json.JSONDecodeError:
        print("DEBUG: JSON parsing failed")
        test_cases = []

    return {"test_cases": test_cases}

@app.post("/download-excel")
async def download_excel(user_story: str = Form(...), test_cases: str = Form(...)):
    test_cases = json.loads(test_cases)

    # Sort by first numeric value in TestData if available
    def sort_key(tc):
        for v in tc["TestData"].values():
            if isinstance(v, (int, float)):
                return v
        return 0
    test_cases.sort(key=sort_key)

    rows = []
    for tc in test_cases:
        steps = tc.get("Steps", [])
        test_data = tc.get("TestData", {})
        expected_main = tc.get("ExpectedResult", "")

        for i, step in enumerate(steps, start=1):
            rows.append({
                "User Story": user_story if i == 1 else "",
                "Test Case ID": tc["TestCaseID"] if i == 1 else "",
                "Description": tc["Description"] if i == 1 else "",
                "Step": i,
                "Step Description": step,
                "Test Data": ", ".join([f"{k}: {v}" for k, v in test_data.items()]),
                "Expected Results": expected_main
            })

        # Blank row after each test case
        rows.append({
            "User Story": "",
            "Test Case ID": "",
            "Description": "",
            "Step": "",
            "Step Description": "",
            "Test Data": "",
            "Expected Results": ""
        })

    # Create DataFrame
    df = pd.DataFrame(rows)

    # Save Excel with formatting
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="TestCases")

        # Auto-adjust column widths and bold headers
        workbook = writer.book
        worksheet = writer.sheets["TestCases"]
        for col in worksheet.columns:
            max_length = max(len(str(cell.value)) if cell.value else 0 for cell in col)
            worksheet.column_dimensions[col[0].column_letter].width = max_length + 2
        for cell in worksheet[1]:
            cell.font = cell.font.copy(bold=True)

    output.seek(0)

    return StreamingResponse(output, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                             headers={"Content-Disposition": "attachment; filename=TestCases.xlsx"})

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8002)