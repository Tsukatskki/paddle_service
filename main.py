"""
PP-StructureV3 FastAPI Service
文档结构化分析服务 - 支持图片和PDF文件的结构化提取
"""
import os
import shutil
import logging
from pathlib import Path
from typing import Optional, List
from datetime import datetime

# 设置环境变量，启用 GPU
os.environ['CUDA_VISIBLE_DEVICES'] = '3'  # 使用GPU 3（内存较空闲）

from fastapi import FastAPI, File, UploadFile, HTTPException, Form
from fastapi.responses import JSONResponse, FileResponse
from fastapi.middleware.cors import CORSMiddleware
from paddleocr import PPStructureV3
from pydantic import BaseModel

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# 创建FastAPI应用
app = FastAPI(
    title="PP-StructureV3 表格提取服务",
    description="基于PaddleOCR的表格识别与提取服务，支持PDF和图片中的表格提取为CSV格式",
    version="2.0.0"
)

# 配置CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 全局变量
pipeline: Optional[PPStructureV3] = None
pipeline_params: dict = {}  # 存储当前pipeline的参数
OUTPUT_DIR = Path("./output")
UPLOAD_DIR = Path("./uploads")

# 确保目录存在
OUTPUT_DIR.mkdir(exist_ok=True, parents=True)
UPLOAD_DIR.mkdir(exist_ok=True, parents=True)


class HealthResponse(BaseModel):
    """健康检查响应"""
    status: str
    message: str
    pipeline_loaded: bool


class AnalysisRequest(BaseModel):
    """分析请求参数"""
    use_doc_orientation_classify: bool = False
    use_doc_unwarping: bool = False
    use_textline_orientation: bool = False
    lang: str = "japan"
    device: str = "gpu"


@app.on_event("startup")
async def startup_event():
    """服务启动时初始化PP-StructureV3管道"""
    global pipeline, pipeline_params
    try:
        logger.info("正在初始化 PP-StructureV3 管道...")
        # 初始化管道，默认使用GPU
        pipeline_params = {
            'use_doc_orientation_classify': False,
            'use_doc_unwarping': False,
            'use_textline_orientation': False,
            'lang': 'japan',
            'device': 'gpu'
        }
        pipeline = PPStructureV3(
            use_doc_orientation_classify=False,
            use_doc_unwarping=False,
            use_textline_orientation=False,
            lang='japan',
            device='gpu'
        )
        logger.info("PP-StructureV3 管道初始化成功")
    except Exception as e:
        logger.error(f"管道初始化失败: {str(e)}")
        pipeline = None


@app.on_event("shutdown")
async def shutdown_event():
    """服务关闭时清理资源"""
    logger.info("服务正在关闭...")
    # 清理临时文件
    try:
        if UPLOAD_DIR.exists():
            shutil.rmtree(UPLOAD_DIR)
            UPLOAD_DIR.mkdir(exist_ok=True)
    except Exception as e:
        logger.error(f"清理临时文件失败: {str(e)}")


@app.get("/", response_model=dict)
async def root():
    """根路径"""
    return {
        "message": "PP-StructureV3 表格提取服务",
        "version": "2.0.0",
        "endpoints": {
            "health": "/health",
            "table": "/table",
            "table_batch": "/table/batch",
            "download": "/download/{timestamp}/{filename}",
            "cleanup": "/cleanup",
            "docs": "/docs"
        }
    }


@app.get("/health", response_model=HealthResponse)
async def health_check():
    """健康检查接口"""
    if pipeline is None:
        return HealthResponse(
            status="error",
            message="Pipeline未初始化",
            pipeline_loaded=False
        )
    return HealthResponse(
        status="healthy",
        message="服务运行正常",
        pipeline_loaded=True
    )


@app.post("/table")
async def extract_tables(
    file: UploadFile = File(...),
    lang: str = Form("japan"),
    device: str = Form("gpu"),
    return_html: bool = Form(False)
):
    """
    从PDF或图片中提取表格并返回CSV文件
    
    参数:
    - file: 上传的文件（支持图片格式：jpg, png, jpeg, bmp; 支持PDF格式）
    - lang: 语言设置（ch: 中文, en: 英文, japan: 日文）
    - device: 推理设备（cpu 或 gpu）
    - return_html: 是否同时返回HTML格式的表格
    
    返回:
    - JSON格式的结果，包含提取的表格数据和CSV文件路径
    """
    global pipeline, pipeline_params
    
    if pipeline is None:
        raise HTTPException(status_code=500, detail="Pipeline未初始化")
    
    # 验证文件类型
    allowed_extensions = {'.jpg', '.jpeg', '.png', '.bmp', '.pdf'}
    file_ext = Path(file.filename).suffix.lower()
    if file_ext not in allowed_extensions:
        raise HTTPException(
            status_code=400,
            detail=f"不支持的文件格式。支持的格式: {', '.join(allowed_extensions)}"
        )
    
    # 保存上传的文件
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    upload_path = UPLOAD_DIR / f"{timestamp}_{file.filename}"
    
    try:
        with open(upload_path, "wb") as buffer:
            content = await file.read()
            buffer.write(content)
        
        logger.info(f"开始提取表格: {file.filename}")
        
        # 重新初始化pipeline（如果参数改变）
        current_params = {
            'use_doc_orientation_classify': False,
            'use_doc_unwarping': False,
            'use_textline_orientation': False,
            'lang': lang,
            'device': device
        }
        
        if pipeline_params != current_params:
            logger.info("重新初始化pipeline以应用新参数...")
            pipeline = PPStructureV3(
                use_doc_orientation_classify=False,
                use_doc_unwarping=False,
                use_textline_orientation=False,
                lang=lang,
                device=device
            )
            pipeline_params.update(current_params)
        
        # 执行分析
        output = pipeline.predict(str(upload_path))
        logger.info(f"Pipeline处理完成，共 {len(output)} 页")
        
        # 处理结果 - 提取表格
        output_dir = OUTPUT_DIR / timestamp
        output_dir.mkdir(exist_ok=True, parents=True)
        csv_dir = output_dir / "csv"
        csv_dir.mkdir(exist_ok=True)
        
        all_tables = []
        csv_files = []
        
        for page_idx, page_result in enumerate(output):
            logger.info(f"========== 处理第 {page_idx + 1} 页 ==========")
            
            # page_result 是一个字典，包含 table_res_list 键
            if not isinstance(page_result, dict):
                logger.warning(f"第 {page_idx + 1} 页结果不是字典类型: {type(page_result)}")
                continue
            
            # 获取表格列表
            table_res_list = page_result.get('table_res_list', [])
            logger.info(f"第 {page_idx + 1} 页检测到 {len(table_res_list)} 个表格")
            
            if not table_res_list:
                logger.info(f"第 {page_idx + 1} 页没有表格")
                continue
            
            # 遍历页面中的所有表格
            table_count = 0
            for table_idx, table_obj in enumerate(table_res_list):
                table_count += 1
                logger.info(f"第 {page_idx + 1} 页 - 表格 #{table_count}")
                table_count += 1
                logger.info(f"第 {page_idx + 1} 页 - 表格 #{table_count}")
                    
                try:
                    # 获取表格HTML内容 - 键名是 pred_html
                    table_html = table_obj.get('pred_html', '')
                    
                    if not table_html:
                        logger.warning(f"第 {page_idx + 1} 页表格 #{table_count} 没有HTML内容")
                        continue
                    
                    # 使用pandas解析HTML表格
                    import pandas as pd
                    from io import StringIO
                    
                    # 解析HTML表格
                    dfs = pd.read_html(StringIO(table_html))
                    
                    if not dfs:
                        logger.warning(f"第 {page_idx + 1} 页表格 #{table_count} 解析失败")
                        continue
                    
                    df = dfs[0]  # 通常只有一个表格
                    
                    # 生成CSV文件名
                    csv_filename = f"page_{page_idx + 1}_table_{table_count}.csv"
                    csv_file = csv_dir / csv_filename
                    
                    # 保存为CSV文件
                    df.to_csv(csv_file, index=False, encoding='utf-8')
                    logger.info(f"CSV文件已保存: {csv_file}")
                    
                    # 将DataFrame转换为列表格式（供前端使用）
                    table_data = [df.columns.tolist()] + df.values.tolist()
                    
                    # 转换为字符串（处理NaN等特殊值）
                    table_data_str = []
                    for row in table_data:
                        row_str = []
                        for cell in row:
                            if pd.isna(cell):
                                row_str.append("")
                            else:
                                row_str.append(str(cell))
                        table_data_str.append(row_str)
                    
                    # 生成CSV字符串内容
                    csv_content = df.to_csv(index=False, encoding='utf-8')
                    
                    table_info = {
                        "page": page_idx + 1,
                        "table_index": table_count,
                        "table_id": f"page_{page_idx + 1}_table_{table_count}",
                        "rows": len(df),
                        "columns": len(df.columns),
                        "csv_filename": csv_filename,
                        "csv_data": table_data_str,  # 完整的表格数据（二维数组）
                        "csv_content": csv_content,  # CSV格式的字符串
                        "headers": df.columns.tolist()
                    }
                    
                    all_tables.append(table_info)
                    csv_files.append(csv_filename)
                    
                except Exception as e:
                    logger.error(f"处理第 {page_idx + 1} 页表格 #{table_count} 时出错: {str(e)}", exc_info=True)
            
            logger.info(f"第 {page_idx + 1} 页共提取 {table_count} 个表格")
            
            # 如果需要HTML格式，保存整页的HTML
            if return_html:
                try:
                    html_dir = output_dir / "html"
                    html_dir.mkdir(exist_ok=True)
                    page_result.save_to_html(save_path=str(html_dir))
                except Exception as e:
                    logger.error(f"保存HTML失败: {e}")
        
        logger.info(f"表格提取完成: {file.filename}, 共提取 {len(all_tables)} 个表格")
        
        return JSONResponse(content={
            "success": True,
            "filename": file.filename,
            "total_pages": len(output),
            "total_tables": len(all_tables),
            "output_dir": str(output_dir.relative_to(OUTPUT_DIR.parent)),
            "csv_files": csv_files,
            "tables": all_tables
        })
        
    except Exception as e:
        logger.error(f"提取表格时出错: {str(e)}")
        raise HTTPException(status_code=500, detail=f"表格提取失败: {str(e)}")
    finally:
        # 清理上传的文件
        if upload_path.exists():
            upload_path.unlink()


@app.post("/table/batch")
async def extract_tables_batch(
    files: List[UploadFile] = File(...),
    lang: str = Form("japan"),
    device: str = Form("gpu"),
    return_html: bool = Form(False)
):
    """
    批量提取多个文档中的表格
    
    参数与 /table 接口相同，但支持上传多个文件
    
    返回:
    - 每个文件的表格提取结果列表
    """
    if pipeline is None:
        raise HTTPException(status_code=500, detail="Pipeline未初始化")
    
    if len(files) > 10:
        raise HTTPException(status_code=400, detail="单次最多上传10个文件")
    
    all_results = []
    
    for file in files:
        try:
            # 调用单文件表格提取
            result = await extract_tables(
                file=file,
                lang=lang,
                device=device,
                return_html=return_html
            )
            all_results.append(result)
        except Exception as e:
            logger.error(f"处理文件 {file.filename} 时出错: {str(e)}")
            all_results.append({
                "success": False,
                "filename": file.filename,
                "error": str(e)
            })
    
    return JSONResponse(content={
        "success": True,
        "total_files": len(files),
        "successful": sum(1 for r in all_results if r.get("success", False)),
        "failed": sum(1 for r in all_results if not r.get("success", False)),
        "results": all_results
    })


@app.get("/download/{timestamp}/{filename}")
async def download_result(timestamp: str, filename: str):
    """
    下载分析结果文件
    
    参数:
    - timestamp: 时间戳（从分析结果中获取）
    - filename: 文件名
    """
    file_path = OUTPUT_DIR / timestamp / filename
    
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="文件不存在")
    
    return FileResponse(
        path=str(file_path),
        filename=filename,
        media_type='application/octet-stream'
    )


@app.delete("/cleanup")
async def cleanup_outputs():
    """清理所有输出文件"""
    try:
        if OUTPUT_DIR.exists():
            shutil.rmtree(OUTPUT_DIR)
            OUTPUT_DIR.mkdir(exist_ok=True)
        
        if UPLOAD_DIR.exists():
            shutil.rmtree(UPLOAD_DIR)
            UPLOAD_DIR.mkdir(exist_ok=True)
        
        return {"success": True, "message": "清理完成"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"清理失败: {str(e)}")


if __name__ == "__main__":
    import uvicorn
    
    # 启动服务
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=1989,
        reload=False,
        log_level="info"
    )
