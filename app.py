"""
Flask Web应用主程序
"""
from flask import Flask, render_template, request, jsonify
from arxiv_fetcher import fetch_papers_by_date_and_subjects
from gemini_scorer import GeminiScorer
from database import Database
import logging
import os

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = Flask(__name__)
app.config['SECRET_KEY'] = 'arxiv-agent-secret-key'

# 初始化数据库
db = Database()

# 初始化Gemini评分器（延迟初始化，等待API key）
scorer = None


def init_scorer():
    """初始化Gemini评分器"""
    global scorer
    if scorer is None:
        scorer = GeminiScorer()
    return scorer


@app.route('/')
def index():
    """主页"""
    return render_template('index.html')


@app.route('/api/search', methods=['POST'])
def search_papers():
    """搜索论文API（只检索和翻译，不进行评分）"""
    try:
        data = request.json
        date = data.get('date')
        subjects = data.get('subjects', [])
        
        if not date or not subjects:
            return jsonify({'error': 'Date and subjects are required'}), 400
        
        logger.info(f"Searching papers for date: {date}, subjects: {subjects}")
        
        # 获取论文
        papers = fetch_papers_by_date_and_subjects(date, subjects, max_results=200)
        
        # 初始化评分器（用于翻译）
        scorer_instance = init_scorer()
        
        # 处理每篇论文：只翻译，不评分
        for paper in papers:
            arxiv_id = paper['arxiv_id']
            
            # 检查数据库中是否已有该论文
            existing_paper = db.get_paper_by_arxiv_id(arxiv_id)
            
            # 翻译摘要（如果还没有翻译）
            if existing_paper and existing_paper.summary_translated:
                # 已有翻译，直接使用
                paper['summary_translated'] = existing_paper.summary_translated
                logger.info(f"Using cached translation for paper {arxiv_id}")
            else:
                # 需要翻译
                if scorer_instance:
                    logger.info(f"Translating summary for paper {arxiv_id}")
                    translated = scorer_instance.translate_summary(paper['summary'])
                    if translated:
                        paper['summary_translated'] = translated
                        # 如果论文已存在，更新翻译
                        if existing_paper:
                            db.update_paper_translation(arxiv_id, translated)
                    else:
                        paper['summary_translated'] = None
                else:
                    paper['summary_translated'] = None
                    logger.warning("Scorer not available, skipping translation")
            
            # 不进行评分，relevance_score设为0
            paper['relevance_score'] = 0.0
            
            # 保存到数据库（不保存关键词和评分）
            db.add_paper(paper, '', date, 0.0)
            
            # 在paper_keyword_scores表中创建占位记录，标记该论文在该日期被搜索过
            # 使用特殊关键词 '__SEARCHED__' 作为标记
            db.add_keyword_score(paper['arxiv_id'], '__SEARCHED__', date, 0.0)
        
        return jsonify({
            'success': True,
            'count': len(papers),
            'papers': papers
        })
    
    except Exception as e:
        logger.error(f"Error in search_papers: {e}")
        return jsonify({'error': str(e)}), 500


@app.route('/api/score', methods=['POST'])
def score_papers():
    """对已有论文进行关键词评分和排序"""
    try:
        data = request.json
        date = data.get('date')
        keywords = data.get('keywords', '')
        
        if not date:
            return jsonify({'error': 'Date is required'}), 400
        
        if not keywords:
            return jsonify({'error': 'Keywords are required for scoring'}), 400
        
        logger.info(f"Scoring papers for date: {date}, keywords: {keywords}")
        
        # 获取该日期的所有论文
        papers = db.get_papers_by_date(date, None, False)
        
        if not papers:
            return jsonify({'error': 'No papers found for this date. Please search first.'}), 404
        
        # 初始化评分器
        scorer_instance = init_scorer()
        if not scorer_instance:
            return jsonify({'error': 'Scorer not available. Please set GEMINI_API_KEY.'}), 500
        
        # 对每篇论文进行评分
        scored_papers = []
        normalized_keywords = keywords.strip()
        
        for paper in papers:
            arxiv_id = paper['arxiv_id']
            
            # 从新的关键词评分表检查是否有缓存
            cached_score = db.get_keyword_score(arxiv_id, normalized_keywords)
            
            if cached_score and cached_score.relevance_score > 0:
                # 使用已有分数
                paper['relevance_score'] = cached_score.relevance_score
                logger.info(f"Using cached relevance score for paper {arxiv_id}")
            else:
                # 需要评分
                logger.info(f"Scoring relevance for paper {arxiv_id}")
                score = scorer_instance.score_relevance(keywords, paper['summary'])
                paper['relevance_score'] = score
                # 保存到关键词评分表
                db.add_keyword_score(arxiv_id, normalized_keywords, date, score)
                # 确保论文基本信息也在数据库中
                db.add_paper(paper, '', date, 0.0)  # 不保存keywords和score到Paper表
            
            scored_papers.append(paper)
        
        # 按相关性排序
        scored_papers.sort(key=lambda x: x['relevance_score'], reverse=True)
        
        return jsonify({
            'success': True,
            'count': len(scored_papers),
            'papers': scored_papers
        })
    
    except Exception as e:
        logger.error(f"Error in score_papers: {e}")
        return jsonify({'error': str(e)}), 500


@app.route('/api/papers', methods=['GET'])
def get_papers():
    """获取论文列表API"""
    try:
        query_date = request.args.get('date')
        keywords = request.args.get('keywords', '')
        sort_by_relevance = request.args.get('sort_by_relevance', 'false').lower() == 'true'
        
        if query_date:
            papers = db.get_papers_by_date(query_date, keywords if keywords else None, sort_by_relevance)
        else:
            papers = db.get_all_papers(keywords if keywords else None, sort_by_relevance)
        
        return jsonify({
            'success': True,
            'count': len(papers),
            'papers': papers
        })
    
    except Exception as e:
        logger.error(f"Error in get_papers: {e}")
        return jsonify({'error': str(e)}), 500


@app.route('/api/check_keywords', methods=['POST'])
def check_keywords():
    """检查数据库中是否已有某个关键词的评分结果，并对未评分的论文进行评分"""
    try:
        data = request.json
        date = data.get('date')
        keywords = data.get('keywords', '')
        
        if not date or not keywords:
            return jsonify({'error': 'Date and keywords are required'}), 400
        
        logger.info(f"Checking cached results for date: {date}, keywords: {keywords}")
        
        # 获取该日期的所有论文（不限制关键词）
        all_papers = db.get_papers_by_date(date, None, False)
        
        if not all_papers:
            return jsonify({
                'success': True,
                'has_cached': False,
                'count': 0,
                'papers': []
            })
        
        # 初始化评分器
        scorer_instance = init_scorer()
        if not scorer_instance:
            return jsonify({'error': 'Scorer not available. Please set GEMINI_API_KEY.'}), 500
        
        # 检查哪些论文已经有该关键词的评分，哪些需要重新评分
        scored_papers = []
        cached_count = 0
        new_scored_count = 0
        
        for paper in all_papers:
            arxiv_id = paper['arxiv_id']
            normalized_keywords = keywords.strip()
            
            # 从新的关键词评分表检查是否有缓存
            cached_score = db.get_keyword_score(arxiv_id, normalized_keywords)
            
            if cached_score and cached_score.relevance_score > 0:
                # 使用已有分数（缓存）
                paper['relevance_score'] = cached_score.relevance_score
                cached_count += 1
                logger.info(f"Using cached relevance score for paper {arxiv_id}: score={cached_score.relevance_score}, keywords='{normalized_keywords}'")
            else:
                # 需要评分
                reason = "no cached score" if not cached_score else f"score={cached_score.relevance_score}"
                logger.info(f"Scoring relevance for paper {arxiv_id} (reason: {reason})")
                score = scorer_instance.score_relevance(keywords, paper['summary'])
                paper['relevance_score'] = score
                # 保存到关键词评分表
                db.add_keyword_score(arxiv_id, normalized_keywords, date, score)
                # 确保论文基本信息也在数据库中
                db.add_paper(paper, '', date, 0.0)  # 不保存keywords和score到Paper表
                new_scored_count += 1
            
            scored_papers.append(paper)
        
        # 按相关性排序
        scored_papers.sort(key=lambda x: x['relevance_score'], reverse=True)
        
        # 如果所有论文都已缓存，返回 has_cached=True；否则返回 has_cached=False（但包含所有论文）
        has_cached = (cached_count == len(all_papers) and cached_count > 0)
        
        logger.info(f"Cache check: {cached_count} cached, {new_scored_count} newly scored, total: {len(scored_papers)}")
        
        return jsonify({
            'success': True,
            'has_cached': has_cached,
            'count': len(scored_papers),
            'papers': scored_papers,
            'cached_count': cached_count,
            'new_scored_count': new_scored_count
        })
    
    except Exception as e:
        logger.error(f"Error in check_keywords: {e}")
        return jsonify({'error': str(e)}), 500


if __name__ == '__main__':
    # 创建templates目录
    os.makedirs('templates', exist_ok=True)
    app.run(debug=True, host='0.0.0.0', port=5123)

