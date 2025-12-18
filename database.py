"""
数据库模型和操作
"""
from sqlalchemy import create_engine, Column, String, Float, Text, DateTime, Integer, text, ForeignKey, UniqueConstraint
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, relationship
from datetime import datetime
import os
import logging

logger = logging.getLogger(__name__)

Base = declarative_base()


class PaperKeywordScore(Base):
    """论文关键词评分表 - 支持每篇论文存储多个关键词的评分"""
    __tablename__ = 'paper_keyword_scores'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    arxiv_id = Column(String(50), nullable=False, index=True)
    keywords = Column(String(500), nullable=False)
    relevance_score = Column(Float, nullable=False, index=True)
    query_date = Column(String(20))
    created_at = Column(DateTime, default=datetime.now)
    
    # 确保同一篇论文的同一关键词只有一条记录
    __table_args__ = (
        UniqueConstraint('arxiv_id', 'keywords', name='uq_paper_keywords'),
    )
    
    def to_dict(self):
        """转换为字典"""
        return {
            'arxiv_id': self.arxiv_id,
            'keywords': self.keywords,
            'relevance_score': self.relevance_score,
            'query_date': self.query_date,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }


class Paper(Base):
    """论文数据模型"""
    __tablename__ = 'papers'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    arxiv_id = Column(String(50), unique=True, nullable=False, index=True)
    title = Column(Text, nullable=False)
    summary = Column(Text, nullable=False)
    summary_translated = Column(Text)  # 翻译后的摘要
    authors = Column(Text)  # 存储为逗号分隔的字符串
    published = Column(String(20))
    updated = Column(String(20))
    pdf_url = Column(String(500))
    primary_category = Column(String(50))
    categories = Column(Text)
    subject = Column(String(50))
    keywords = Column(String(500))  # 用户查询的关键词
    relevance_score = Column(Float, default=0.0, index=True)
    query_date = Column(String(20))  # 用户查询的日期
    created_at = Column(DateTime, default=datetime.now)
    
    def to_dict(self):
        """转换为字典"""
        return {
            'id': self.id,
            'arxiv_id': self.arxiv_id,
            'title': self.title,
            'summary': self.summary,
            'summary_translated': self.summary_translated,
            'authors': self.authors.split(',') if self.authors else [],
            'published': self.published,
            'updated': self.updated,
            'pdf_url': self.pdf_url,
            'primary_category': self.primary_category,
            'categories': self.categories.split(',') if self.categories else [],
            'subject': self.subject,
            'keywords': self.keywords,
            'relevance_score': self.relevance_score,
            'query_date': self.query_date,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }


class Database:
    """数据库操作类"""
    
    def __init__(self, db_path: str = 'arxiv_papers.db'):
        """
        初始化数据库
        
        Args:
            db_path: 数据库文件路径
        """
        self.db_path = db_path
        self.engine = create_engine(f'sqlite:///{db_path}', echo=False)
        Base.metadata.create_all(self.engine)
        
        # 检查并添加新字段（如果不存在）
        self._migrate_database()
        
        Session = sessionmaker(bind=self.engine)
        self.session = Session()
    
    def _migrate_database(self):
        """数据库迁移：添加新字段和表"""
        try:
            with self.engine.connect() as conn:
                # 检查summary_translated字段是否存在
                result = conn.execute(text("""
                    SELECT COUNT(*) FROM pragma_table_info('papers') 
                    WHERE name='summary_translated'
                """))
                if result.scalar() == 0:
                    # 字段不存在，添加它
                    conn.execute(text("ALTER TABLE papers ADD COLUMN summary_translated TEXT"))
                    conn.commit()
                    logger.info("Added summary_translated column to papers table")
                
                # 检查paper_keyword_scores表是否存在
                result = conn.execute(text("""
                    SELECT name FROM sqlite_master 
                    WHERE type='table' AND name='paper_keyword_scores'
                """))
                if result.scalar() is None:
                    # 表不存在，创建它
                    PaperKeywordScore.__table__.create(self.engine)
                    logger.info("Created paper_keyword_scores table")
        except Exception as e:
            # 如果表不存在或其他错误，create_all会处理
            logger.warning(f"Migration check failed (this is OK if table is new): {e}")
    
    def add_paper(self, paper_data: dict, keywords: str, query_date: str, relevance_score: float):
        """
        添加论文到数据库（不保存关键词和评分，这些保存在paper_keyword_scores表中）
        
        Args:
            paper_data: 论文数据字典
            keywords: 查询关键词（不再保存到Paper表）
            query_date: 查询日期（不再保存到Paper表）
            relevance_score: 相关性分数（不再保存到Paper表）
        """
        # 检查是否已存在
        existing = self.session.query(Paper).filter_by(arxiv_id=paper_data['arxiv_id']).first()
        
        if existing:
            # 更新现有记录（保留已有的翻译，不更新keywords和relevance_score）
            existing.title = paper_data['title']
            existing.summary = paper_data['summary']
            # 如果已有翻译，保留它；如果没有，保持为None
            if 'summary_translated' in paper_data and paper_data['summary_translated']:
                existing.summary_translated = paper_data['summary_translated']
            existing.authors = ','.join(paper_data['authors'])
            existing.published = paper_data['published']
            existing.updated = paper_data.get('updated')
            existing.pdf_url = paper_data['pdf_url']
            existing.primary_category = paper_data['primary_category']
            existing.categories = ','.join([str(cat) for cat in paper_data['categories']])
            existing.subject = paper_data['subject']
        else:
            # 创建新记录（不保存keywords和relevance_score）
            paper = Paper(
                arxiv_id=paper_data['arxiv_id'],
                title=paper_data['title'],
                summary=paper_data['summary'],
                summary_translated=paper_data.get('summary_translated'),
                authors=','.join(paper_data['authors']),
                published=paper_data['published'],
                updated=paper_data.get('updated'),
                pdf_url=paper_data['pdf_url'],
                primary_category=paper_data['primary_category'],
                categories=','.join([str(cat) for cat in paper_data['categories']]),
                subject=paper_data['subject']
            )
            self.session.add(paper)
        
        self.session.commit()
        
        # 只有在有关键词和评分时才保存到关键词评分表
        if keywords and keywords.strip() and relevance_score > 0:
            self.add_keyword_score(paper_data['arxiv_id'], keywords, query_date, relevance_score)
    
    def add_keyword_score(self, arxiv_id: str, keywords: str, query_date: str, relevance_score: float):
        """
        添加或更新关键词评分
        
        Args:
            arxiv_id: arXiv ID
            keywords: 关键词
            query_date: 查询日期
            relevance_score: 相关性分数
        """
        # 检查是否已存在该关键词的评分
        existing_score = self.session.query(PaperKeywordScore).filter_by(
            arxiv_id=arxiv_id,
            keywords=keywords.strip()
        ).first()
        
        if existing_score:
            # 更新现有评分
            existing_score.relevance_score = relevance_score
            existing_score.query_date = query_date
        else:
            # 创建新评分记录
            score = PaperKeywordScore(
                arxiv_id=arxiv_id,
                keywords=keywords.strip(),
                relevance_score=relevance_score,
                query_date=query_date
            )
            self.session.add(score)
        
        self.session.commit()
    
    def get_keyword_score(self, arxiv_id: str, keywords: str):
        """
        获取指定论文和关键词的评分
        
        Args:
            arxiv_id: arXiv ID
            keywords: 关键词
        
        Returns:
            评分记录或None
        """
        return self.session.query(PaperKeywordScore).filter_by(
            arxiv_id=arxiv_id,
            keywords=keywords.strip()
        ).first()
    
    def get_papers_by_date(self, query_date: str, keywords: str = None, sort_by_relevance: bool = False):
        """
        根据日期获取论文，如果指定了关键词，会从paper_keyword_scores表获取评分
        
        Args:
            query_date: 查询日期
            keywords: 可选的关键词过滤
            sort_by_relevance: 是否按相关性排序
        
        Returns:
            论文列表（包含关键词评分）
        """
        if keywords and keywords.strip():
            # 如果指定了关键词，从paper_keyword_scores表获取该日期和关键词的评分
            score_query = self.session.query(PaperKeywordScore).filter_by(
                keywords=keywords.strip(),
                query_date=query_date
            )
            
            if sort_by_relevance:
                score_query = score_query.order_by(PaperKeywordScore.relevance_score.desc())
            
            scores = score_query.all()
            arxiv_ids = [score.arxiv_id for score in scores]
            
            # 获取对应的论文
            papers = self.session.query(Paper).filter(Paper.arxiv_id.in_(arxiv_ids)).all() if arxiv_ids else []
            
            # 创建arxiv_id到评分的映射
            score_map = {score.arxiv_id: score.relevance_score for score in scores}
            
            # 组合论文和评分
            result = []
            for paper in papers:
                paper_dict = paper.to_dict()
                paper_dict['relevance_score'] = score_map.get(paper.arxiv_id, 0.0)
                paper_dict['keywords'] = keywords.strip()
                result.append(paper_dict)
            
            # 如果需要按相关性排序，已经在上面的查询中排序了
            if sort_by_relevance:
                result.sort(key=lambda x: x['relevance_score'], reverse=True)
            
            return result
        else:
            # 没有指定关键词，通过paper_keyword_scores表获取该日期的所有论文
            # 使用特殊关键词 '__SEARCHED__' 来获取该日期搜索过的所有论文
            score_query = self.session.query(PaperKeywordScore).filter_by(
                query_date=query_date,
                keywords='__SEARCHED__'
            )
            scores = score_query.all()
            
            if scores:
                # 有搜索记录，获取这些论文（去重）
                arxiv_ids = list(set([score.arxiv_id for score in scores]))
                papers = self.session.query(Paper).filter(Paper.arxiv_id.in_(arxiv_ids)).all()
            else:
                # 没有搜索记录，可能该日期还没有搜索过，返回空列表
                papers = []
            
            result = []
            for paper in papers:
                paper_dict = paper.to_dict()
                paper_dict['relevance_score'] = 0.0
                paper_dict['keywords'] = ''
                result.append(paper_dict)
            return result
    
    def get_all_papers(self, keywords: str = None, sort_by_relevance: bool = False):
        """
        获取所有论文，如果指定了关键词，会从paper_keyword_scores表获取评分
        
        Args:
            keywords: 可选的关键词过滤
            sort_by_relevance: 是否按相关性排序
        
        Returns:
            论文列表（包含关键词评分）
        """
        if keywords:
            # 如果指定了关键词，从paper_keyword_scores表获取
            score_query = self.session.query(PaperKeywordScore).filter_by(
                keywords=keywords.strip()
            )
            
            if sort_by_relevance:
                score_query = score_query.order_by(PaperKeywordScore.relevance_score.desc())
            
            scores = score_query.all()
            arxiv_ids = [score.arxiv_id for score in scores]
            
            # 获取对应的论文
            papers = self.session.query(Paper).filter(Paper.arxiv_id.in_(arxiv_ids)).all() if arxiv_ids else []
            
            # 创建arxiv_id到评分的映射
            score_map = {score.arxiv_id: score.relevance_score for score in scores}
            
            # 组合论文和评分
            result = []
            for paper in papers:
                paper_dict = paper.to_dict()
                paper_dict['relevance_score'] = score_map.get(paper.arxiv_id, 0.0)
                paper_dict['keywords'] = keywords.strip()
                result.append(paper_dict)
            
            # 如果需要按相关性排序，已经在上面的查询中排序了
            if sort_by_relevance:
                result.sort(key=lambda x: x['relevance_score'], reverse=True)
            
            return result
        else:
            # 没有指定关键词，返回所有论文（不包含评分）
            query = self.session.query(Paper)
            query = query.order_by(Paper.created_at.desc())
            papers = query.all()
            result = []
            for paper in papers:
                paper_dict = paper.to_dict()
                paper_dict['relevance_score'] = 0.0
                paper_dict['keywords'] = ''
                result.append(paper_dict)
            return result
    
    def get_paper_by_arxiv_id(self, arxiv_id: str):
        """
        根据arxiv_id获取论文
        
        Args:
            arxiv_id: arXiv ID
        
        Returns:
            论文对象或None
        """
        return self.session.query(Paper).filter_by(arxiv_id=arxiv_id).first()
    
    def update_paper_translation(self, arxiv_id: str, translated_summary: str):
        """
        更新论文的翻译摘要
        
        Args:
            arxiv_id: arXiv ID
            translated_summary: 翻译后的摘要
        """
        paper = self.get_paper_by_arxiv_id(arxiv_id)
        if paper:
            paper.summary_translated = translated_summary
            self.session.commit()
            return True
        return False
    
    def close(self):
        """关闭数据库连接"""
        self.session.close()

