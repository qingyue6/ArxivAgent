"""
arXiv论文检索模块
"""
import arxiv
from datetime import datetime
from typing import List, Dict
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def fetch_papers_by_date_and_subjects(
    date: str,
    subjects: List[str],
    max_results: int = 100
) -> List[Dict]:
    """
    根据日期和主题检索arXiv论文
    
    Args:
        date: 日期字符串，格式为 'YYYYMMDD' 或 'YYYY-MM-DD'
        subjects: 主题列表，例如 ['cs.AI', 'cs.LG']
        max_results: 最大结果数量
    
    Returns:
        论文列表，每个论文包含标题、摘要、作者等信息
    """
    # 解析日期
    if '-' in date:
        date_obj = datetime.strptime(date, '%Y-%m-%d')
    else:
        date_obj = datetime.strptime(date, '%Y%m%d')
    
    date_str = date_obj.strftime('%Y%m%d')
    date_str_next = (date_obj.replace(day=date_obj.day + 1)).strftime('%Y%m%d')
    
    papers = []
    
    # 为每个subject构建查询
    for subject in subjects:
        # 构建查询：subject + 发布时间范围（使用lastUpdatedDate，这是arXiv的发布时间）
        query = f'cat:{subject} AND lastUpdatedDate:[{date_str}000000 TO {date_str_next}000000]'
        
        logger.info(f"Searching arXiv with query: {query}")
        
        try:
            search = arxiv.Search(
                query=query,
                max_results=max_results,
                sort_by=arxiv.SortCriterion.LastUpdatedDate
            )
            
            for result in search.results():
                paper = {
                    'arxiv_id': result.entry_id.split('/')[-1],
                    'title': result.title,
                    'summary': result.summary,
                    'authors': [author.name for author in result.authors],
                    'published': result.published.strftime('%Y-%m-%d'),
                    'updated': result.updated.strftime('%Y-%m-%d') if result.updated else None,
                    'pdf_url': result.pdf_url,
                    'primary_category': result.primary_category,
                    'categories': result.categories,
                    'subject': subject
                }
                papers.append(paper)
                logger.info(f"Found paper: {paper['title'][:50]}...")
        
        except Exception as e:
            logger.error(f"Error fetching papers for subject {subject}: {e}")
            continue
    
    # 去重（基于arxiv_id）
    seen_ids = set()
    unique_papers = []
    for paper in papers:
        if paper['arxiv_id'] not in seen_ids:
            seen_ids.add(paper['arxiv_id'])
            unique_papers.append(paper)
    
    logger.info(f"Total unique papers found: {len(unique_papers)}")
    return unique_papers

