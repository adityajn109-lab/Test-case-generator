from autogen_ext.models.openai import AzureOpenAIChatCompletionClient
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

model_client = AzureOpenAIChatCompletionClient(
    model=os.environ["AZURE_OPENAI_MODEL"],  # e.g., "gpt-4" or "gpt-35-turbo"
    deployment=os.environ["AZURE_OPENAI_DEPLOYMENT_NAME"],  # Your deployment name
    api_version=os.environ["AZURE_OPENAI_API_VERSION"],     # e.g., "2024-02-15-preview"
    endpoint=os.environ["AZURE_OPENAI_ENDPOINT"],           # e.g., "https://<your-resource>.openai.azure.com/"
    api_key=os.environ["AZURE_OPENAI_API_KEY"],             # Your Azure OpenAI key
)