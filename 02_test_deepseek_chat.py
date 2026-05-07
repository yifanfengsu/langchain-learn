import os
from dotenv import load_dotenv
from langchain_deepseek import ChatDeepSeek

load_dotenv()

llm = ChatDeepSeek(
    model=os.getenv("DEEPSEEK_MODEL", "deepseek-v4-flash"),
    temperature=0,
    max_retries=2,
)
# NOTE model 使用那个deep seek模型  temperature随机性，0最稳定  max_retries 失败后重试次数


resp = llm.invoke("用三句话解释 LangChain 是什么，以及它和 RAG 的关系。")

print("=== 回答 ===")
print(resp.content)

print("\n=== usage_metadata ===")
print(getattr(resp, "usage_metadata", None))

print("\n=== response_metadata ===")
print(getattr(resp, "response_metadata", None))
