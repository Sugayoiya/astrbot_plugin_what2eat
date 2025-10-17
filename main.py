import json
import random
import os
from typing import List
from astrbot.api.event import filter, AstrMessageEvent
from astrbot.api.star import Context, Star, register
from astrbot.api import logger, llm_tool


@register("what2eat", "Sugayoiya", "吃什么喝什么推荐插件，支持LLM函数调用", "1.0.0", "https://github.com/Sugayoiya/astrbot_plugin_what2eat.git")
class What2EatPlugin(Star):
    def __init__(self, context: Context):
        super().__init__(context)
        self.eating_data = {}
        self.drinks_data = {}
        self.plugin_dir = os.path.dirname(os.path.abspath(__file__))

    async def initialize(self):
        """初始化插件，加载数据文件"""
        try:
            # 加载 eating.json
            eating_path = os.path.join(self.plugin_dir, "eating.json")
            with open(eating_path, "r", encoding="utf-8") as f:
                self.eating_data = json.load(f)
            
            # 加载 drinks.json
            drinks_path = os.path.join(self.plugin_dir, "drinks.json")
            with open(drinks_path, "r", encoding="utf-8") as f:
                self.drinks_data = json.load(f)
            
            logger.info("吃什么喝什么插件初始化完成")
        except Exception as e:
            logger.error(f"加载数据文件失败: {str(e)}")

    async def terminate(self):
        """清理资源"""
        logger.info("吃什么喝什么插件已关闭")

    def _get_random_foods(self, count: int = 5) -> List[str]:
        """随机获取食物列表"""
        foods = self.eating_data.get("basic_food", [])
        if len(foods) <= count:
            return foods
        return random.sample(foods, count)

    def _get_random_drinks(self, count: int = 5) -> List[tuple]:
        """随机获取饮品列表，返回(品牌, 饮品)元组列表"""
        drinks_list = []
        for brand, drinks in self.drinks_data.items():
            for drink in drinks:
                drinks_list.append((brand, drink))
        
        if len(drinks_list) <= count:
            return drinks_list
        return random.sample(drinks_list, count)

    # ==================== 命令处理器 ====================
    
    @filter.command("吃什么", "what2eat")
    async def cmd_what_to_eat(self, event: AstrMessageEvent):
        """推荐今天吃什么 - 随机给出5种美食建议"""
        try:
            foods = self._get_random_foods(5)
            if not foods:
                yield event.plain_result("😔 暂无美食数据")
                return
            
            text = "🍜 今天吃什么？为你推荐：\n\n"
            for i, food in enumerate(foods, 1):
                text += f"{i}. {food}\n"
            text += "\n💡 不满意？再发一次指令试试！"
            
            yield event.plain_result(text)
        except Exception as e:
            logger.error(f"推荐美食失败: {str(e)}")
            yield event.plain_result(f"❌ 推荐失败: {str(e)}")

    @filter.command("喝什么", "what2drink")
    async def cmd_what_to_drink(self, event: AstrMessageEvent):
        """推荐今天喝什么 - 随机给出5种饮品建议"""
        try:
            drinks = self._get_random_drinks(5)
            if not drinks:
                yield event.plain_result("😔 暂无饮品数据")
                return
            
            text = "🥤 今天喝什么？为你推荐：\n\n"
            for i, (brand, drink) in enumerate(drinks, 1):
                text += f"{i}. {brand} - {drink}\n"
            text += "\n💡 不满意？再发一次指令试试！"
            
            yield event.plain_result(text)
        except Exception as e:
            logger.error(f"推荐饮品失败: {str(e)}")
            yield event.plain_result(f"❌ 推荐失败: {str(e)}")

    # ==================== LLM 工具函数 ====================
    
    @llm_tool(name="recommend_food")
    async def recommend_food(self, event: AstrMessageEvent, preference: str = "") -> str:
        """根据用户偏好推荐美食。AI可以根据用户的口味偏好、饮食习惯等从食物库中推荐5种合适的美食。
        
        Args:
            preference(string): 用户的偏好描述，如"想吃辣的"、"清淡一点"、"快餐"等，可选参数
            
        Returns:
            包含可用食物列表的JSON字符串，AI需要从中选择5种合适的推荐给用户
        """
        try:
            foods = self.eating_data.get("basic_food", [])
            
            result = {
                "preference": preference if preference else "无特殊偏好",
                "available_foods": foods,
                "total_count": len(foods),
                "instruction": "请从available_foods中根据用户偏好选择5种最合适的美食推荐给用户。如果用户没有特殊偏好，可以随机选择5种。"
            }
            
            return json.dumps(result, ensure_ascii=False)
        except Exception as e:
            logger.error(f"AI推荐美食失败: {str(e)}")
            return json.dumps({"error": f"获取美食数据失败: {str(e)}"}, ensure_ascii=False)

    @llm_tool(name="recommend_drink")
    async def recommend_drink(self, event: AstrMessageEvent, preference: str = "") -> str:
        """根据用户偏好推荐饮品。AI可以根据用户的口味偏好、品牌偏好等从饮品库中推荐5种合适的饮品。
        
        Args:
            preference(string): 用户的偏好描述，如"想喝奶茶"、"想喝咖啡"、"一点点"等，可选参数
            
        Returns:
            包含可用饮品列表的JSON字符串，AI需要从中选择5种合适的推荐给用户，格式为"品牌 - 饮品名"
        """
        try:
            # 构建饮品列表，包含品牌信息
            drinks_with_brand = {}
            all_drinks = []
            
            for brand, drinks in self.drinks_data.items():
                drinks_with_brand[brand] = drinks
                for drink in drinks:
                    all_drinks.append(f"{brand} - {drink}")
            
            result = {
                "preference": preference if preference else "无特殊偏好",
                "drinks_by_brand": drinks_with_brand,
                "all_drinks_formatted": all_drinks,
                "total_count": len(all_drinks),
                "brands": list(drinks_with_brand.keys()),
                "instruction": "请从all_drinks_formatted中根据用户偏好选择5种最合适的饮品推荐给用户，保持'品牌 - 饮品名'的格式。如果用户没有特殊偏好，可以从不同品牌中随机选择5种。"
            }
            
            return json.dumps(result, ensure_ascii=False)
        except Exception as e:
            logger.error(f"AI推荐饮品失败: {str(e)}")
            return json.dumps({"error": f"获取饮品数据失败: {str(e)}"}, ensure_ascii=False)
