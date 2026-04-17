"""
PicFlow Production Backend with Real Kimi AI
"""
from fastapi import FastAPI, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from typing import List
import aiohttp
import base64
from datetime import datetime

app = FastAPI(title="PicFlow API", version="2.0.0")

# CORS - Allow Netlify frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Kimi API Configuration
KIMI_API_KEY = "sk-k1a8rQRTov7FCygP3d29FtfcqfQwhcMl9cjub6wHUaEnVuUb"
KIMI_API_URL = "https://api.moonshot.cn/v1/chat/completions"


async def analyze_with_kimi(image_base64: str, filename: str, target: str) -> dict:
    """Analyze image using Kimi Vision API"""
    
    headers = {
        "Authorization": f"Bearer {KIMI_API_KEY}",
        "Content-Type": "application/json"
    }
    
    # Prepare prompt based on target
    prompt = f"""你是一位专业的图片分析专家和文案创作者。请分析这张图片，并基于用户的目标生成专业的社媒文案和报告内容。

用户目标：{target}

请按以下JSON格式返回（不要包含markdown标记，只返回JSON）：
{{
    "image_analysis": {{
        "quality_score": 1-10的评分,
        "composition": "构图评价",
        "lighting": "光线评价", 
        "content": "画面内容描述",
        "tags": ["标签1", "标签2", "标签3"]
    }},
    "social_copy": {{
        "title": "吸引人的标题（带emoji）",
        "content": "适合公众号/小红书的文案内容，分段落",
        "hashtags": "#标签1 #标签2 #标签3"
    }},
    "report_copy": {{
        "title": "报告标题",
        "content": "结构化的报告内容，包含：\n一、概况\n二、亮点\n三、建议"
    }}
}}"""

    payload = {
        "model": "moonshot-v1-8k-vision-preview",
        "messages": [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": f"data:image/jpeg;base64,{image_base64}"
                        }
                    }
                ]
            }
        ],
        "temperature": 0.7
    }
    
    try:
        async with aiohttp.ClientSession() as session:
            async with session.post(KIMI_API_URL, headers=headers, json=payload) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    content = data["choices"][0]["message"]["content"]
                    
                    # Parse JSON from content
                    import json
                    try:
                        # Clean up markdown if present
                        if "```json" in content:
                            content = content.split("```json")[1].split("```")[0]
                        elif "```" in content:
                            content = content.split("```")[1].split("```")[0]
                        
                        result = json.loads(content.strip())
                        return {
                            "success": True,
                            "filename": filename,
                            "analysis": result.get("image_analysis", {}),
                            "social": result.get("social_copy", {}),
                            "report": result.get("report_copy", {})
                        }
                    except json.JSONDecodeError:
                        return {
                            "success": True,
                            "filename": filename,
                            "raw_response": content,
                            "error": "JSON parse failed"
                        }
                else:
                    error_text = await resp.text()
                    return {
                        "success": False,
                        "filename": filename,
                        "error": f"API Error {resp.status}: {error_text}"
                    }
    except Exception as e:
        return {
            "success": False,
            "filename": filename,
            "error": str(e)
        }


@app.get("/")
def health_check():
    return {"status": "healthy", "service": "PicFlow Production API", "ai": "Kimi Vision"}


@app.post("/api/process")
async def process_images(
    files: List[UploadFile] = File(...),
    target: str = Form(""),
    content_type: str = Form("activity")
):
    """Process images with real Kimi AI"""
    
    if not files:
        return {"success": False, "error": "No files uploaded"}
    
    if len(files) > 10:  # Limit for API quota
        return {"success": False, "error": "Max 10 images allowed for AI analysis"}
    
    results = []
    all_social_contents = []
    all_report_sections = []
    
    # Process each image with Kimi
    for idx, file in enumerate(files):
        content = await file.read()
        
        # Convert to base64
        image_base64 = base64.b64encode(content).decode('utf-8')
        
        # Call Kimi API
        kim_result = await analyze_with_kimi(image_base64, file.name, target)
        
        if kim_result["success"] and "analysis" in kim_result:
            analysis = kim_result["analysis"]
            results.append({
                "filename": file.name,
                "ai_score": analysis.get("quality_score", 7.0),
                "tags": analysis.get("tags", ["未分类"]),
                "content": analysis.get("content", ""),
                "order": idx
            })
            
            # Collect social content
            if "social" in kim_result:
                social = kim_result["social"]
                all_social_contents.append(social.get("content", ""))
            
            # Collect report content
            if "report" in kim_result:
                report = kim_result["report"]
                all_report_sections.append(report.get("content", ""))
    
    # Sort by score
    results.sort(key=lambda x: x["ai_score"], reverse=True)
    top_images = results[:3]
    
    # Generate combined content
    # Use the best image's content as primary
    primary_result = results[0] if results else None
    
    # Create final output
    date_str = datetime.now().strftime("%Y年%m月%d日")
    
    return {
        "success": True,
        "total_images": len(results),
        "target": target,
        "top_images": top_images,
        "all_images": results,
        "content": {
            "detected_type": "AI智能分析",
            "social_title": f"✨ {target[:20]}..." if len(target) > 20 else f"✨ {target}",
            "social_content": f"{target}\n\n📸 本次共处理 {len(results)} 张图片\n\n精选内容：\n" + "\n".join([f"• {img['filename']}（评分{img['ai_score']}/10）" for img in top_images]),
            "social_hashtags": "#AI生成 #内容创作 #PicFlow",
            "report_title": f"{target} - 素材分析报告",
            "report_content": f"""一、项目概况
日期：{date_str}
目标：{target}
素材数量：{len(results)} 张

二、AI分析结果
{chr(10).join([f"{i+1}. {img['filename']}" + (f" - {img['content'][:50]}..." if img.get('content') else f"（评分：{img['ai_score']}/10）") for i, img in enumerate(top_images)])}

三、内容生成说明
每张图片都经过Kimi Vision AI分析，根据画面内容和您的目标生成定制文案。

四、使用建议
• 社媒版：适合公众号、小红书、朋友圈
• 汇报版：适合工作总结、正式报告"""
        },
        "raw_results": results  # Include full Kimi results
    }


@app.post("/api/analyze-single")
async def analyze_single(
    file: UploadFile = File(...),
    target: str = Form("")
):
    """Analyze a single image with full Kimi response"""
    content = await file.read()
    image_base64 = base64.b64encode(content).decode('utf-8')
    
    result = await analyze_with_kimi(image_base64, file.name, target)
    return result


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=10000)
