# arXiv论文检索与排序系统

一个基于Python的arXiv论文检索系统，使用LLM进行相关性评分，并提供Web界面进行论文浏览和排序。

## 功能特性

- 🔍 **arXiv论文检索**: 根据日期和多个主题检索arXiv论文
- 🤖 **AI相关性评分**: 使用OpenRouter LLM评估关键词与论文摘要的相关性
- 💾 **数据持久化**: 使用SQLite数据库存储论文信息
- 🌐 **Web界面**: 美观的Web界面展示论文，支持按相关性排序
- 📊 **智能排序**: 基于AI评分的结果排序

## 安装步骤

1. **克隆或下载项目**

2. **安装依赖**
```bash
pip install -r requirements.txt
```

3. **设置OpenRouter API密钥**
创建 `.env` 文件（需要安装python-dotenv）：
```
OPENROUTER_API_KEY=your-openrouter-api-key-here
MODEL_NAME='google/gemini-2.5-flash-lite'
```

## 使用方法

1. **启动Web服务器**
```bash
python app.py
```

2. **打开浏览器访问**
```
http://localhost:5123
```

3. **使用界面**
   - 选择查询日期
   - 输入arXiv主题（多个主题用逗号分隔，例如：`cs.AI, cs.LG, cs.CV`）
   - 可选：输入关键词用于相关性评分
   - 点击"搜索论文"按钮

4. **查看结果**
   - 论文列表会显示在页面上
   - 可以按相关性或日期排序
   - 点击论文标题可以查看PDF

## arXiv主题示例

- `cs.AI` - 人工智能
- `cs.LG` - 机器学习
- `cs.CV` - 计算机视觉
- `cs.CL` - 计算语言学
- `cs.NE` - 神经网络与进化计算
- `math.OC` - 优化与控制
- `physics.quant-ph` - 量子物理

完整列表请参考：https://arxiv.org/category_taxonomy

## 项目结构

```
ArxivAgent/
├── app.py                 # Flask Web应用主程序
├── arxiv_fetcher.py      # arXiv论文检索模块
├── gemini_scorer.py      # Gemini API相关性评分模块
├── database.py           # 数据库模型和操作
├── templates/
│   └── index.html        # Web界面
├── requirements.txt      # Python依赖
├── README.md            # 项目说明
└── arxiv_papers.db      # SQLite数据库（运行后自动创建）
```

## API接口

### POST /api/search
搜索论文并评分

请求体：
```json
{
  "date": "20240101",
  "subjects": ["cs.AI", "cs.LG"],
  "keywords": "deep learning"
}
```

### GET /api/papers
获取已存储的论文

查询参数：
- `date`: 查询日期（可选）
- `keywords`: 关键词（可选）
- `sort_by_relevance`: true/false（是否按相关性排序）

## 注意事项

1. **API密钥**: 需要有效的Gemini API密钥才能使用相关性评分功能
2. **日期格式**: 日期格式为 `YYYYMMDD` 或 `YYYY-MM-DD`
3. **主题格式**: 多个主题用逗号分隔，例如 `cs.AI, cs.LG`
4. **性能**: 大量论文的评分可能需要较长时间，请耐心等待

## 许可证

MIT License

