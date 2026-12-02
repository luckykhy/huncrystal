# -*- coding: utf-8 -*-
"""
魂晶国际化模块 - 提供统一的消息文本管理。

使用方式:
    from core.i18n import t
    print(t('ui.welcome'))
    print(t('cmd.tools_available', count=5))
"""

_MESSAGES = {
    # === ui组（core/ui.py使用） ===
    "ui.banner_subtitle": "便携开发环境管理器",
    "ui.welcome": "欢迎使用魂晶！",
    "ui.welcome_desc": "你的便携开发环境管理器。",
    "ui.welcome_hint": "输入数字选择，或直接输入命令。",
    "ui.welcome_example_hint": "例如，",
    "ui.welcome_example_num": "1",
    "ui.welcome_example_text": " 安装工具，或输入 ",
    "ui.welcome_example_cmd": "huncrystal install jdk@21",
    "ui.menu_install": "安装工具",
    "ui.menu_list": "查看所有可用工具",
    "ui.menu_installed": "显示已安装工具",
    "ui.menu_detect": "扫描系统环境",
    "ui.menu_updates": "检查更新",
    "ui.menu_activate": "激活/切换工具",
    "ui.menu_doctor": "环境诊断",
    "ui.menu_uninstall": "卸载工具",
    "ui.menu_exit": "或按 Ctrl+C",
    "ui.menu_select": "选择",
    "ui.system_label": "系统:",
    "ui.huncrystal_label": "魂晶:",
    "ui.active_label": "已激活:",
    "ui.tools_detected": "{count} 个工具已检测",
    "ui.tools_installed": "{count} 个已安装",
    "ui.tools_active": "{count} 个已激活",
    "ui.quick_actions": "快速操作：",
    "ui.next_steps": "下一步",
    "ui.exit": "退出",

    # === cmd组（core/cli.py使用） ===
    "cmd.tools_available": "{count} 个工具可用",
    "cmd.installed_count": "{count} 个已安装",
    "cmd.not_installed": "未安装",
    "cmd.no_tools_yet": "还没有安装任何工具。",
    "cmd.run_list_hint": "运行 {cmd} 查看可用工具。",
    "cmd.search_no_result": "没有找到匹配 '{query}' 的工具",
    "cmd.search_results": "'{query}' 的搜索结果 ({count} 个):",
    "cmd.versions_header": "{name} ({key}) - {total} 个可用, {installed} 个已安装",
    "cmd.install_start": "正在安装 {tool}@{version}...",
    "cmd.install_success": "安装成功！",
    "cmd.install_failed": "安装失败：{reason}",
    "cmd.already_installed": "{tool}@{version} 已安装。",
    "cmd.uninstall_confirm": "确定要卸载 {tool}@{version} 吗？",
    "cmd.uninstall_success": "卸载成功！",
    "cmd.uninstall_cancelled": "已取消。",
    "cmd.activate_success": "已激活 {tool}@{version}",
    "cmd.deactivate_success": "已停用 {tool}",
    "cmd.detect_title": "系统环境检测",
    "cmd.detect_found": "已检测到",
    "cmd.detect_not_found": "未检测到",
    "cmd.doctor_title": "环境诊断",
    "cmd.doctor_ok": "一切正常！",
    "cmd.doctor_issues": "发现 {count} 个问题：",
    "cmd.update_checking": "正在检查更新...",
    "cmd.update_available": "{tool}: {current} → {latest}",
    "cmd.update_up_to_date": "所有工具已是最新版本。",
    "cmd.env_activated": "环境已激活（仅当前终端）",
    "cmd.env_no_active": "没有已激活的工具。",
    "cmd.gui_starting": "正在启动 Web 管理界面...",
    "cmd.gui_url": "浏览器已打开: {url}",
    "cmd.gui_stop_hint": "按 Ctrl+C 停止服务器",
    "cmd.gui_browser_fallback": "pywebview 不可用，使用浏览器模式",
    "cmd.unknown_command": "未知命令：{cmd}",
    "cmd.usage": "用法: {usage}",

    # === col组（表格列头） ===
    "col.tool": "工具",
    "col.name": "名称",
    "col.latest": "最新版",
    "col.status": "状态",
    "col.version": "版本",
    "col.active": "激活",
    "col.size": "大小",
    "col.location": "位置",

    # === status组 ===
    "status.active": "已激活",
    "status.active_badge": "[已激活]",
    "status.inactive_badge": "[--]",
    "status.installed": "已安装",
    "status.available": "可用",
    "status.not_installed": "未安装",
    "status.versions_installed": "{count} 个版本已安装",
    "status.total_size": "总计: {size} MB",

    # === error组 ===
    "error.unknown_tool": "未知工具：{tool}",
    "error.unknown_tool_hint": "运行 {cmd} 查看可用工具。",
    "error.no_versions": "没有找到 {tool} 的可用版本。",
    "error.version_not_found": "版本 {version} 不存在。",
    "error.download_failed": "下载失败：{reason}",
    "error.extract_failed": "解压失败：{reason}",
    "error.network_error": "网络错误：{reason}",

    # === help组（命令帮助文本） ===
    "help.description": "魂晶 - 便携开发环境管理器",
    "help.cmd_list": "列出所有可用工具",
    "help.cmd_installed": "显示已安装的工具",
    "help.cmd_install": "安装工具 (例: install jdk@21)",
    "help.cmd_uninstall": "卸载工具",
    "help.cmd_use": "激活/切换工具版本",
    "help.cmd_versions": "查看工具可用版本",
    "help.cmd_search": "搜索工具",
    "help.cmd_detect": "检测系统已有工具",
    "help.cmd_doctor": "环境诊断",
    "help.cmd_update": "检查工具更新",
    "help.cmd_env": "生成环境激活脚本",
    "help.cmd_gui": "启动 Web 管理界面",
}


def t(key, **kwargs):
    """获取国际化文本。

    Args:
        key: 消息键名，如 'ui.welcome' 或 'cmd.tools_available'
        **kwargs: 格式化参数，如 count=5

    Returns:
        格式化后的中文文本。若key不存在则返回key本身。
    """
    message = _MESSAGES.get(key, key)
    if kwargs:
        try:
            return message.format(**kwargs)
        except (KeyError, IndexError, ValueError):
            return message
    return message
