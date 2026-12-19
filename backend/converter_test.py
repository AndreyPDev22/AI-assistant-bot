from fastapi import FastAPI, File, UploadFile

from app.chats.service import extract_text

app = FastAPI()

@app.post("/convert")
async def convert(file: UploadFile =  File(...)):
    return {"result": extract_text(file, await file.read())}

# uvicorn converter_test:app --reload