"""
使用Gemini API进行相关性评分
通过OpenAI标准接口格式通过OpenRouter调用Gemini API
"""
import os
from openai import OpenAI
from typing import List
import logging
import re
from dotenv import load_dotenv

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class GeminiScorer:
    
    def __init__(self, api_key: str = None, model_name: str = 'google/gemini-2.5-flash-lite'):
        self.api_key = api_key or os.getenv('OPENROUTER_API_KEY')
        self.model_name = 'google/gemini-2.5-flash-lite' or os.getenv('MODEL_NAME')
        
        if not self.api_key:
            raise ValueError("GEMINI_API_KEY not found. Please set it as environment variable or pass as argument.")

        base_url = 'https://openrouter.ai/api/v1'
        
        self.model_name = model_name
        
        self.client = OpenAI(
            api_key=self.api_key,
            base_url=base_url
        )
    
    def score_relevance(self, keywords: str, summary: str) -> float:
        """
        评估关键词与摘要的相关性
        
        Args:
            keywords: 用户提供的关键词
            summary: 论文摘要
        
        Returns:
            相关性分数 (0-1之间的浮点数)
        """
        prompt = f"""请评估以下关键词与论文摘要的相关性，并给出一个0到1之间的分数。
分数越高表示相关性越强：
- 1.0: 完全相关，摘要直接涉及关键词的核心内容
- 0.7-0.9: 高度相关，摘要与关键词有很强的关联
- 0.4-0.6: 中等相关，摘要与关键词有一定关联
- 0.1-0.3: 低相关，摘要与关键词关联较弱
- 0.0: 不相关

关键词: {keywords}

论文摘要: {summary}

请只返回一个0到1之间的浮点数，不要包含任何其他文字。"""
        
        try:
            # 使用OpenAI标准接口调用
            response = self.client.chat.completions.create(
                model=self.model_name,
                messages=[
                    {
                        "role": "user",
                        "content": prompt
                    }
                ],
                temperature=0.3,
                max_tokens=50
            )
            
            # 提取响应内容
            score_text = response.choices[0].message.content.strip()
            
            # 尝试提取数字
            match = re.search(r'0?\.\d+|1\.0|0', score_text)
            if match:
                score = float(match.group())
                # 确保分数在0-1范围内
                score = max(0.0, min(1.0, score))
                return score
            else:
                logger.warning(f"Could not parse score from response: {score_text}")
                return 0.5  # 默认分数
        except Exception as e:
            logger.error(f"Error scoring relevance: {e}")
            return 0.0
    
    def score_batch(self, keywords: str, summaries: List[str]) -> List[float]:
        """
        批量评估相关性
        
        Args:
            keywords: 用户提供的关键词
            summaries: 摘要列表
        
        Returns:
            相关性分数列表
        """
        scores = []
        for i, summary in enumerate(summaries):
            logger.info(f"Scoring paper {i+1}/{len(summaries)}")
            score = self.score_relevance(keywords, summary)
            scores.append(score)
        return scores
    
    def translate_summary(self, summary: str, target_language: str = '中文') -> str:
        """
        翻译摘要
        
        Args:
            summary: 原始摘要
            target_language: 目标语言，默认为'中文'
        
        Returns:
            翻译后的摘要
        """
        prompt = f"""请将以下英文论文摘要翻译成{target_language}。要求：
1. 保持学术性和专业性
2. 翻译准确、流畅
3. 保持原文的格式和结构
4. 只返回翻译结果，不要添加任何解释或注释

论文摘要：
{summary}

翻译结果："""
        
        try:
            # 使用OpenAI标准接口调用
            response = self.client.chat.completions.create(
                model=self.model_name,
                messages=[
                    {
                        "role": "user",
                        "content": prompt
                    }
                ],
                temperature=0.3,
                max_tokens=2000
            )
            
            # 提取翻译内容
            translated_text = response.choices[0].message.content.strip()
            return translated_text
        except Exception as e:
            logger.error(f"Error translating summary: {e}")
            return ""  # 翻译失败返回空字符串

