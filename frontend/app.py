"""
MiniFlow 前端 - Streamlit 应用
"""

import streamlit as st
import requests
import json
import uuid
import re
from typing import Optional, Generator, Dict, Any

# 配置
API_BASE_URL = "http://localhost:8000"
DEFAULT_SESSION_ID = "default_session"

# 页面配置
st.set_page_config(
    page_title="MiniFlow AI Agent",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded",
)

# 初始化 session state
if "session_id" not in st.session_state:
    st.session_state.session_id = str(uuid.uuid4())
if "chat_history" not in st.session_state:
    st.session_state.chat_history = []
if "skills" not in st.session_state:
    st.session_state.skills = []
if "selected_skill" not in st.session_state:
    st.session_state.selected_skill = None
if "uploaded_files" not in st.session_state:
    st.session_state.uploaded_files = []


def call_api(endpoint: str, method: str = "GET", data: Optional[dict] = None):
    """调用后端 API"""
    url = f"{API_BASE_URL}{endpoint}"

    try:
        if method == "GET":
            response = requests.get(url)
        elif method == "POST":
            response = requests.post(url, json=data)
        elif method == "DELETE":
            response = requests.delete(url)
        else:
            return None

        response.raise_for_status()
        return response.json()
    except requests.exceptions.RequestException as e:
        st.error(f"API 调用失败: {str(e)}")
        return None


def load_skills():
    """加载技能列表"""
    result = call_api("/skills")
    if result and "skills" in result:
        st.session_state.skills = result["skills"]


def send_message(message: str, stream: bool = True):
    """发送消息到 Agent

    Args:
        message: 用户消息
        stream: 是否使用流式响应，默认为 True

    Returns:
        如果 stream=False，返回完整的响应字典
        如果 stream=True，返回一个生成器，产生流式事件
    """
    # 获取技能选择
    skill_selection = st.session_state.selected_skill

    data = {
        "message": message,
        "session_id": st.session_state.session_id,
        "stream": stream,
        "skill_selection": skill_selection,
    }

    if stream:
        # 流式响应
        endpoint = "/chat/stream"

        def stream_generator():
            """流式响应生成器"""
            url = f"{API_BASE_URL}{endpoint}"
            try:
                with requests.post(url, json=data, stream=True) as response:
                    response.raise_for_status()

                    # 解析 SSE 格式
                    buffer = ""
                    for chunk in response.iter_content(
                        chunk_size=1024, decode_unicode=True
                    ):
                        if chunk:
                            buffer += chunk
                            # 分割 SSE 事件
                            while "\n\n" in buffer:
                                event_data, buffer = buffer.split("\n\n", 1)

                                # 提取 data: 前缀
                                if event_data.startswith("data: "):
                                    event_json = event_data[6:]  # 去掉 "data: "
                                    try:
                                        event = json.loads(event_json)
                                        yield event
                                    except json.JSONDecodeError:
                                        continue

            except requests.exceptions.RequestException as e:
                yield {
                    "type": "error",
                    "content": f"流式请求失败: {str(e)}",
                    "session_id": st.session_state.session_id,
                    "done": True,
                }

        return stream_generator()
    else:
        # 非流式响应
        endpoint = "/chat"
        result = call_api(endpoint, method="POST", data=data)
        return result


def upload_files(files):
    """上传文件到后端沙箱"""
    if not files:
        return None

    try:
        url = f"{API_BASE_URL}/upload/"

        # 构建multipart/form-data请求
        files_data = []
        for file in files:
            # Streamlit返回的是BytesIO对象，需要读取内容
            file_content = file.getvalue()
            # 使用原文件名
            files_data.append(("files", (file.name, file_content, file.type)))

        # 添加session_id作为查询参数
        params = {"session_id": st.session_state.session_id}

        # 发送请求
        response = requests.post(url, files=files_data, params=params)
        response.raise_for_status()

        result = response.json()

        # 更新已上传文件列表
        if result.get("success") and "files" in result:
            st.session_state.uploaded_files.extend(result["files"])

        return result

    except requests.exceptions.RequestException as e:
        st.error(f"文件上传失败: {str(e)}")
        return None
    except Exception as e:
        st.error(f"文件上传处理出错: {e}")
        return None


def clear_chat():
    """清空聊天记录"""
    st.session_state.chat_history = []
    # 可选：清除服务器端记忆
    call_api(f"/memory/{st.session_state.session_id}", method="DELETE")
    st.success("聊天记录已清空")


# 侧边栏
with st.sidebar:
    st.title("🤖 MiniFlow")
    st.markdown("---")

    # 会话管理
    st.subheader("会话管理")
    col1, col2 = st.columns(2)
    with col1:
        if st.button("新建会话", use_container_width=True):
            st.session_state.session_id = str(uuid.uuid4())
            st.session_state.chat_history = []
            st.success(f"新会话: {st.session_state.session_id[:8]}...")
            st.rerun()

    with col2:
        if st.button("清空聊天", use_container_width=True):
            clear_chat()
            st.rerun()

    st.text(f"会话ID: {st.session_state.session_id[:8]}...")

    # 技能选择
    st.markdown("---")
    st.subheader("技能选择")

    if st.button("刷新技能列表"):
        load_skills()

    if st.session_state.skills:
        skill_names = [skill["name"] for skill in st.session_state.skills]
        options = ["无", "自动选择技能"] + skill_names
        selected = st.selectbox("选择技能", options=options, index=0)
        if selected == "无":
            st.session_state.selected_skill = None
            st.info("未选择技能，Agent将使用所有可用技能")
        elif selected == "自动选择技能":
            st.session_state.selected_skill = "auto"
            st.info("已启用自动技能选择，Agent将根据您的问题自动选择最合适的技能")
        else:
            st.session_state.selected_skill = selected
            st.info(f"已选择技能: {selected}")
    else:
        st.info("暂无可用技能")

    # 文件上传
    st.markdown("---")
    st.subheader("文件上传")

    uploaded_files = st.file_uploader(
        "选择文件",
        type=["txt", "md", "py", "json", "yaml", "yml"],
        accept_multiple_files=True,
    )

    if uploaded_files and st.button("上传文件", use_container_width=True):
        result = upload_files(uploaded_files)
        if result and result.get("success"):
            st.success(result["message"])

    # 已上传文件列表
    if st.session_state.uploaded_files:
        st.markdown("**已上传文件:**")
        for file in st.session_state.uploaded_files:
            st.text(f"• {file}")

    # 记忆查询
    st.markdown("---")
    st.subheader("记忆查询")

    if st.button("查看会话记忆"):
        result = call_api(f"/memory/{st.session_state.session_id}")
        if result and result.get("memories"):
            st.info(f"找到 {result['count']} 条记忆")
            for memory in result["memories"][:3]:  # 显示前3条
                st.text(f"- {memory['text'][:50]}...")
        else:
            st.info("暂无记忆")

    # 系统信息
    st.markdown("---")
    st.subheader("系统信息")
    st.markdown(f"""
    - **API 地址**: {API_BASE_URL}
    - **会话数**: 1
    - **文件数**: {len(st.session_state.uploaded_files)}
    - **技能数**: {len(st.session_state.skills)}
    """)

# 主界面
st.title("💬 MiniFlow AI Agent")
st.markdown("与您的智能助手对话，支持文件操作、代码执行和网页搜索。")

# 聊天历史显示
chat_container = st.container()
with chat_container:
    for chat in st.session_state.chat_history:
        with st.chat_message("user"):
            st.markdown(chat["user"])

        with st.chat_message("assistant"):
            st.markdown(chat["assistant"])

            # 显示工具调用（如果有）
            if chat.get("tool_calls"):
                with st.expander("工具调用详情"):
                    for tool in chat["tool_calls"]:
                        st.code(f"{tool['name']}({tool['args']})")

# 聊天输入
if prompt := st.chat_input("输入您的消息..."):
    # 添加用户消息到历史
    st.session_state.chat_history.append(
        {"user": prompt, "assistant": "", "tool_calls": []}
    )

    # 显示用户消息
    with st.chat_message("user"):
        st.markdown(prompt)

    # 获取助手响应
    with st.chat_message("assistant"):
        message_placeholder = st.empty()

        # 发送请求（默认使用流式）
        result = send_message(prompt, stream=True)

        if result:
            # 初始化变量
            full_response = ""
            tool_calls = []
            memory_used = False
            error_occurred = False

            # 检查返回的是生成器（流式）还是字典（非流式）
            if hasattr(result, "__iter__") and not isinstance(result, dict):
                # 流式响应：遍历事件
                for event in result:
                    event_type = event.get("type")
                    content = event.get("content")
                    done = event.get("done", False)

                    if event_type == "text":
                        # 文本流式块
                        full_response += content
                        message_placeholder.markdown(full_response + "▌")

                    elif event_type == "tool_call":
                        # 工具调用事件
                        if isinstance(content, dict):
                            tool_calls.append(
                                {
                                    "name": content.get("name"),
                                    "args": content.get("args"),
                                }
                            )
                            # 可以显示工具调用通知
                            st.caption(f"🛠️ 调用工具: {content.get('name')}")

                    elif event_type == "tool_result":
                        # 工具结果事件
                        if isinstance(content, dict):
                            st.caption(f"✅ 工具 {content.get('name')} 执行完成")

                    elif event_type == "complete":
                        # 完成事件，包含最终响应和工具调用
                        if isinstance(content, dict):
                            final_response = content.get("response", "")
                            if final_response and not full_response:
                                full_response = final_response
                                message_placeholder.markdown(full_response)
                            final_tool_calls = content.get("tool_calls", [])
                            if final_tool_calls:
                                tool_calls = final_tool_calls

                    elif event_type == "error":
                        # 错误事件
                        message_placeholder.error(f"错误: {content}")
                        error_occurred = True
                        break

                    elif event_type == "start":
                        # 开始事件
                        st.caption("🔄 开始处理...")

                    # 如果事件标记为完成，结束流
                    if done:
                        break

                # 移除光标
                if not error_occurred:
                    message_placeholder.markdown(full_response)

            else:
                # 非流式响应（向后兼容）
                response = result.get("response", "未收到响应")
                tool_calls = result.get("tool_calls", [])
                memory_used = result.get("memory_used", False)

                # 显示助手响应
                message_placeholder.markdown(response)
                full_response = response

            # 更新聊天历史（除非发生错误）
            if not error_occurred:
                st.session_state.chat_history[-1]["assistant"] = full_response
                st.session_state.chat_history[-1]["tool_calls"] = tool_calls

                # 显示工具调用
                if tool_calls:
                    with st.expander("工具调用详情"):
                        for tool in tool_calls:
                            st.code(f"{tool['name']}({tool['args']})")

                # 显示记忆使用情况
                if memory_used:
                    st.caption("ℹ️ 使用了相关记忆")
        else:
            message_placeholder.error("请求失败，请检查后端服务")

# 初始化时加载技能
if not st.session_state.skills:
    load_skills()

# 页脚
st.markdown("---")
st.caption("MiniFlow v0.1.0 | 基于 LangGraph 的 AI Agent 系统")
