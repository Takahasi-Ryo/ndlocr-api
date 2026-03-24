"""
ndlocr-lite OCR API Server
PDF/画像ファイルを受け取り、ndlocr-liteでOCR処理してテキストを返す
"""

import os
import uuid
import shutil
import subprocess
import tempfile

from fastapi import FastAPI, File, UploadFile, HTTPException, Depends, Header
from fastapi.responses import JSONResponse

app = FastAPI(title="ndlocr-lite OCR API")

NDLOCR_SRC = "/app/ndlocr-lite/src"
API_KEY = os.environ.get("OCR_API_KEY", "")


def verify_api_key(x_api_key: str = Header(default="")):
    if API_KEY and x_api_key != API_KEY:
        raise HTTPException(status_code=401, detail="Invalid API key")


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.post("/ocr", dependencies=[Depends(verify_api_key)])
async def ocr(file: UploadFile = File(...)):
    if not file.filename:
        raise HTTPException(status_code=400, detail="No file provided")

    ext = file.filename.rsplit(".", 1)[-1].lower() if "." in file.filename else ""
    if ext not in ("pdf", "jpg", "jpeg", "png", "tiff", "bmp"):
        raise HTTPException(status_code=400, detail=f"Unsupported file type: {ext}")

    tmp_dir = os.path.join(tempfile.gettempdir(), f"ocr_{uuid.uuid4().hex}")
    os.makedirs(tmp_dir, exist_ok=True)
    result_dir = os.path.join(tmp_dir, "result")
    os.makedirs(result_dir, exist_ok=True)

    try:
        # ファイルを一時保存
        file_bytes = await file.read()

        if ext == "pdf":
            # PDF → 画像変換（pypdfium2）
            img_path = os.path.join(tmp_dir, "input.jpg")
            pdf_path = os.path.join(tmp_dir, "input.pdf")
            with open(pdf_path, "wb") as f:
                f.write(file_bytes)

            try:
                import pypdfium2 as pdfium
                from PIL import Image

                pdf = pdfium.PdfDocument(pdf_path)
                page = pdf[0]
                bitmap = page.render(scale=2)
                img = bitmap.to_pil()
                img.save(img_path, "JPEG", quality=95)
            except Exception as e:
                raise HTTPException(status_code=500, detail=f"PDF to image conversion failed: {str(e)}")
        else:
            # 画像ファイルはそのまま保存
            img_path = os.path.join(tmp_dir, f"input.{ext}")
            with open(img_path, "wb") as f:
                f.write(file_bytes)

        # ndlocr-lite でOCR実行
        try:
            subprocess.run(
                ["python3", os.path.join(NDLOCR_SRC, "ocr.py"), "--sourceimg", img_path, "--output", result_dir],
                timeout=120,
                cwd=NDLOCR_SRC,
                check=True,
                capture_output=True,
                text=True,
            )
        except subprocess.TimeoutExpired:
            raise HTTPException(status_code=504, detail="OCR processing timed out")
        except subprocess.CalledProcessError as e:
            raise HTTPException(status_code=500, detail=f"OCR processing failed: {e.stderr[:500]}")

        # 結果テキストを読み取り
        txt_path = os.path.join(result_dir, "input.txt")
        if not os.path.exists(txt_path):
            raise HTTPException(status_code=500, detail="OCR produced no output")

        with open(txt_path, "r", encoding="utf-8") as f:
            text = f.read()

        return JSONResponse(content={"text": text})

    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", "8000")))
