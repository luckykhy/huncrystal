/* HunCrystal Web UI - Application Logic */

// ===== API Cache =====
const apiCache = {};
const CACHE_TTL = 30000; // 30 seconds

function getCached(key) {
    const entry = apiCache[key];
    if (entry && Date.now() - entry.time < CACHE_TTL) {
        return entry.data;
    }
    return null;
}

function setCache(key, data) {
    apiCache[key] = { data: data, time: Date.now() };
}

function clearCache(key) {
    if (key) {
        delete apiCache[key];
    } else {
        Object.keys(apiCache).forEach(function(k) { delete apiCache[k]; });
    }
}

// ===== API Call Helper =====
async function apiCall(endpoint, method, body) {
    var options = {
        method: method || "GET",
        headers: {}
    };
    if (body) {
        options.headers["Content-Type"] = "application/json";
        options.body = JSON.stringify(body);
    }
    try {
        var response = await fetch("/api/" + endpoint, options);
        var data = await response.json();
        return data;
    } catch (err) {
        return { ok: false, error: "网络请求失败: " + err.message };
    }
}

// ===== Toast Notifications =====
function showToast(message, type) {
    type = type || "info";
    var container = document.getElementById("toast-container");
    var toast = document.createElement("div");
    toast.className = "toast " + type;
    toast.textContent = message;
    container.appendChild(toast);

    setTimeout(function() {
        toast.style.animation = "slideOut 0.3s ease forwards";
        setTimeout(function() {
            if (toast.parentNode) {
                toast.parentNode.removeChild(toast);
            }
        }, 300);
    }, 3000);
}

// ===== Page Navigation =====
function showPage(page) {
    // Update nav active state
    var navItems = document.querySelectorAll(".nav-item");
    navItems.forEach(function(item) {
        item.classList.remove("active");
        if (item.getAttribute("data-page") === page) {
            item.classList.add("active");
        }
    });

    // Show/hide pages
    var pages = document.querySelectorAll(".page");
    pages.forEach(function(p) {
        p.classList.remove("active");
    });
    var target = document.getElementById("page-" + page);
    if (target) {
        target.classList.add("active");
    }

    // Load data for the page
    switch (page) {
        case "dashboard":
            loadDashboard();
            break;
        case "tools":
            loadTools();
            break;
        case "installed":
            loadInstalled();
            break;
        case "detect":
            loadDetect();
            break;
        case "updates":
            loadUpdates();
            break;
    }
}

// ===== Dashboard =====
async function loadDashboard() {
    var toolsData = getCached("tools");
    if (!toolsData) {
        toolsData = await apiCall("tools");
        if (toolsData.ok) setCache("tools", toolsData);
    }

    var installedData = getCached("installed");
    if (!installedData) {
        installedData = await apiCall("installed");
        if (installedData.ok) setCache("installed", installedData);
    }

    if (toolsData.ok) {
        document.getElementById("stat-available").textContent = toolsData.tools.length;

        var installedCount = 0;
        var activeCount = 0;
        toolsData.tools.forEach(function(tool) {
            installedCount += tool.installed_versions.length;
            if (tool.active_version) activeCount++;
        });
        document.getElementById("stat-installed").textContent = installedCount;
        document.getElementById("stat-active").textContent = activeCount;
    }
}

// ===== Tools Library =====
async function loadTools() {
    var container = document.getElementById("tools-list");
    container.innerHTML = '<div class="loading">加载中...</div>';

    var data = getCached("tools");
    if (!data) {
        data = await apiCall("tools");
        if (data.ok) setCache("tools", data);
    }

    if (!data.ok) {
        container.innerHTML = '<div class="empty-state"><div class="empty-icon">⚠️</div><p>加载失败: ' + (data.error || "未知错误") + '</p></div>';
        return;
    }

    if (data.tools.length === 0) {
        container.innerHTML = '<div class="empty-state"><div class="empty-icon">📭</div><p>工具库为空</p></div>';
        return;
    }

    var html = "";
    data.tools.forEach(function(tool) {
        html += renderToolCard(tool);
    });
    container.innerHTML = html;
}

function renderToolCard(tool) {
    var statusHtml = "";
    if (tool.active_version) {
        statusHtml += '<span class="tool-status status-active">已激活 v' + escapeHtml(tool.active_version) + '</span> ';
    }
    if (tool.installed_versions.length > 0) {
        statusHtml += '<span class="tool-status status-installed">已安装 ' + tool.installed_versions.length + ' 个版本</span>';
    }

    var categoryMap = {
        "language": "编程语言",
        "build": "构建工具",
        "vcs": "版本控制",
        "runtime": "运行环境",
        "container": "容器工具",
        "tool": "开发工具"
    };
    var categoryText = categoryMap[tool.category] || tool.category || "其他";

    var versionsHtml = "";
    if (tool.versions.length > 0) {
        versionsHtml = '<div class="tool-versions">';
        versionsHtml += '<label>选择版本</label>';
        versionsHtml += '<select id="ver-' + tool.key + '">';
        tool.versions.forEach(function(ver) {
            var installed = tool.installed_versions.indexOf(ver) !== -1;
            versionsHtml += '<option value="' + escapeHtml(ver) + '">' + escapeHtml(ver) + (installed ? ' (已安装)' : '') + '</option>';
        });
        versionsHtml += '</select></div>';
    }

    var actionsHtml = '<div class="tool-actions">';
    actionsHtml += '<button class="btn btn-primary btn-sm" onclick="installTool(\'' + escapeHtml(tool.key) + '\')">安装</button>';
    if (tool.installed_versions.length > 0) {
        actionsHtml += '<button class="btn btn-success btn-sm" onclick="activateTool(\'' + escapeHtml(tool.key) + '\')">激活</button>';
    }
    actionsHtml += '</div>';

    return '<div class="tool-card">' +
        '<div class="tool-card-header">' +
        '<span class="tool-name">' + escapeHtml(tool.name) + '</span>' +
        '<span class="tool-category">' + escapeHtml(categoryText) + '</span>' +
        '</div>' +
        (statusHtml ? '<div>' + statusHtml + '</div>' : '') +
        '<p class="tool-desc">' + escapeHtml(tool.description || "暂无描述") + '</p>' +
        versionsHtml +
        actionsHtml +
        '</div>';
}

// ===== Installed Tools =====
var customToolsData = []; // 最近一次 custom/list 结果，供编辑回填

async function loadInstalled() {
    var container = document.getElementById("installed-list");
    container.innerHTML = '<div class="loading">正在检测系统环境...</div>';

    // Load managed installs, system detection and custom tools
    clearCache("installed");
    var data = await apiCall("installed");
    if (data.ok) setCache("installed", data);
    var detectData = await apiCall("detect");
    var customData = await apiCall("custom/list");
    customToolsData = (customData.ok && customData.tools) ? customData.tools : [];

    var html = "";

    // Section 1: System detected tools
    if (detectData.ok && detectData.detected) {
        var detected = detectData.detected;
        var foundTools = [];
        Object.keys(detected).forEach(function(key) {
            if (detected[key].found) foundTools.push({key: key, info: detected[key]});
        });

        if (foundTools.length > 0) {
            var scanHint = "";
            if (detectData.cached === false) {
                scanHint = "刚刚扫描";
            } else if (detectData.scanned_at) {
                scanHint = "扫描于 " + formatTimeAgo(detectData.scanned_at);
            }
            html += '<div class="env-section">';
            html += '<h3 style="margin:0 0 12px;color:#8be9fd;">系统已安装的环境';
            if (scanHint) {
                html += ' <span class="scan-hint">' + escapeHtml(scanHint) + '</span>';
            }
            html += '</h3>';
            html += '<div class="detect-grid">';
            foundTools.forEach(function(item) {
                var searchText = (item.key + " " + (item.info.path || "") + " " + (item.info.version || "")).toLowerCase();
                html += '<div class="detect-card" data-search="' + escapeHtml(searchText) + '">';
                html += '<div class="detect-icon">✅</div>';
                html += '<div class="detect-info">';
                html += '<div class="detect-name">' + escapeHtml(item.key) + '</div>';
                html += '<div class="detect-version">版本: ' + escapeHtml(item.info.version) + '</div>';
                if (item.info.path) {
                    html += '<div class="detect-path">路径: ' + escapeHtml(item.info.path) + '</div>';
                }
                html += '</div>';
                html += '<span class="detect-status detect-found">已检测到</span>';
                html += '<div class="detect-actions">';
                html += '<button class="btn btn-info btn-sm" onclick="portabilizeTool(\'' + escapeHtml(item.key) + '\', \'' + escapeHtml(item.info.path) + '\', \'' + escapeHtml(item.info.version) + '\')">便携化</button>';
                html += '<button class="btn btn-danger btn-sm" onclick="deleteSystemTool(\'' + escapeHtml(item.key) + '\', \'' + escapeHtml(item.info.path) + '\')">🗑 卸载删除</button>';
                html += '</div>';
                html += '</div>';
            });
            html += '</div>';
            html += '</div>';
        }
    }

    // Section 2: Managed installs (via HunCrystal)
    if (data.ok && data.installed.length > 0) {
        html += '<div class="env-section">';
        html += '<h3 style="margin:24px 0 12px;color:#50fa7b;">通过魂晶管理的工具</h3>';
        html += '<table class="data-table">';
        html += '<thead><tr><th>工具</th><th>版本</th><th>状态</th><th>大小</th><th>安装时间</th><th>操作</th></tr></thead>';
        html += '<tbody>';
        data.installed.forEach(function(item) {
            html += renderInstalledRow(item);
        });
        html += '</tbody></table>';
        html += '</div>';
    }

    // Section 3: Custom registered tools
    if (customToolsData.length > 0) {
        html += '<div class="env-section">';
        html += '<h3 style="margin:24px 0 12px;color:#ffb86c;">自定义注册的工具</h3>';
        html += '<table class="data-table">';
        html += '<thead><tr><th>名称</th><th>路径</th><th>版本</th><th>备注</th><th>状态</th><th>操作</th></tr></thead>';
        html += '<tbody>';
        customToolsData.forEach(function(item) {
            html += renderCustomRow(item);
        });
        html += '</tbody></table>';
        html += '</div>';
    }

    if (html === "") {
        html = '<div class="empty-state"><div class="empty-icon">🔍</div><p>未检测到任何开发工具</p></div>';
    }

    container.innerHTML = html;
    filterEnvironments();
}

function renderCustomRow(item) {
    var statusHtml = item.exists
        ? '<span class="active-badge yes">✅ 路径有效</span>'
        : '<span class="path-invalid">⚠️ 路径失效</span>';

    var actionsHtml = '<button class="btn btn-secondary btn-sm" onclick="showCustomDialog(\'' + escapeHtml(item.id) + '\')">编辑</button> ';
    actionsHtml += '<button class="btn btn-danger btn-sm" onclick="deleteCustomTool(\'' + escapeHtml(item.id) + '\', \'' + escapeHtml(item.name) + '\')">删除</button>';

    var searchText = ((item.name || "") + " " + (item.path || "") + " " + (item.version || "")).toLowerCase();

    return '<tr data-search="' + escapeHtml(searchText) + '">' +
        '<td>' + escapeHtml(item.name) + '</td>' +
        '<td>' + escapeHtml(item.path) + '</td>' +
        '<td>' + escapeHtml(item.version || "-") + '</td>' +
        '<td>' + escapeHtml(item.note || "-") + '</td>' +
        '<td>' + statusHtml + '</td>' +
        '<td>' + actionsHtml + '</td>' +
        '</tr>';
}

function renderInstalledRow(item) {
    var activeHtml = item.active
        ? '<span class="active-badge yes">已激活</span>'
        : '<span class="active-badge no">未激活</span>';

    var timeStr = item.installed_at ? formatTime(item.installed_at) : "-";

    var actionsHtml = '';
    if (!item.active) {
        actionsHtml += '<button class="btn btn-success btn-sm" onclick="activateTool(\'' + escapeHtml(item.key) + '\', \'' + escapeHtml(item.version) + '\')">激活</button> ';
    }
    actionsHtml += '<button class="btn btn-warning btn-sm" onclick="reinstallTool(\'' + escapeHtml(item.key) + '\', \'' + escapeHtml(item.version) + '\')">重装</button> ';
    actionsHtml += '<button class="btn btn-danger btn-sm" onclick="uninstallTool(\'' + escapeHtml(item.key) + '\', \'' + escapeHtml(item.version) + '\')">卸载</button>';

    var searchText = ((item.name || "") + " " + (item.key || "") + " " + (item.version || "")).toLowerCase();

    return '<tr data-search="' + escapeHtml(searchText) + '">' +
        '<td>' + escapeHtml(item.name) + '</td>' +
        '<td>' + escapeHtml(item.version) + '</td>' +
        '<td>' + activeHtml + '</td>' +
        '<td>' + escapeHtml(item.size_human || "-") + '</td>' +
        '<td>' + escapeHtml(timeStr) + '</td>' +
        '<td>' + actionsHtml + '</td>' +
        '</tr>';
}

// ===== System Detection =====
async function loadDetect() {
    var container = document.getElementById("detect-list");
    container.innerHTML = '<div class="loading">正在扫描系统，请稍候...</div>';

    var data = await apiCall("detect");

    if (!data.ok) {
        container.innerHTML = '<div class="empty-state"><div class="empty-icon">⚠️</div><p>检测失败: ' + (data.error || "未知错误") + '</p></div>';
        return;
    }

    var detected = data.detected;
    var keys = Object.keys(detected);

    if (keys.length === 0) {
        container.innerHTML = '<div class="empty-state"><div class="empty-icon">🔍</div><p>未检测到任何工具</p></div>';
        return;
    }

    var html = "";
    keys.forEach(function(key) {
        var info = detected[key];
        var icon = info.found ? "✅" : "❌";
        var statusClass = info.found ? "detect-found" : "detect-missing";
        var statusText = info.found ? "已检测到" : "未找到";

        html += '<div class="detect-card">';
        html += '<div class="detect-icon">' + icon + '</div>';
        html += '<div class="detect-info">';
        html += '<div class="detect-name">' + escapeHtml(key) + '</div>';
        if (info.found) {
            html += '<div class="detect-version">版本: ' + escapeHtml(info.version) + '</div>';
            if (info.path) {
                html += '<div class="detect-path">' + escapeHtml(info.path) + '</div>';
            }
        }
        html += '</div>';
        html += '<span class="detect-status ' + statusClass + '">' + statusText + '</span>';
        html += '</div>';
    });

    container.innerHTML = html;
    showToast("系统检测完成", "success");
}

// ===== Updates =====
async function loadUpdates() {
    var container = document.getElementById("updates-list");
    container.innerHTML = '<div class="loading">正在检查更新...</div>';

    var data = await apiCall("updates");

    if (!data.ok) {
        container.innerHTML = '<div class="empty-state"><div class="empty-icon">⚠️</div><p>检查失败</p></div>';
        return;
    }

    if (data.updates.length === 0) {
        container.innerHTML = '<div class="empty-state"><div class="empty-icon">🎉</div><p>所有工具都是最新版本</p></div>';
        return;
    }

    var html = "";
    data.updates.forEach(function(item) {
        html += '<div class="update-card">';
        html += '<div class="update-info">';
        html += '<h4>' + escapeHtml(item.name) + '</h4>';
        html += '<p>当前版本: ' + escapeHtml(item.current) + ' → 可用: ' + escapeHtml(item.available.join(", ")) + '</p>';
        html += '</div>';
        html += '<button class="btn btn-primary btn-sm" onclick="installTool(\'' + escapeHtml(item.key) + '\', \'' + escapeHtml(item.available[0]) + '\')">更新</button>';
        html += '</div>';
    });

    container.innerHTML = html;
    showToast("更新检查完成", "info");
}

// ===== Actions =====
async function installTool(tool, version) {
    if (!version) {
        var select = document.getElementById("ver-" + tool);
        if (select) {
            version = select.value;
        }
    }
    if (!version) {
        showToast("请选择要安装的版本", "error");
        return;
    }

    showToast("正在安装 " + tool + "@" + version + "...", "info");

    var data = await apiCall("install", "POST", { tool: tool, version: version });
    clearCache();

    if (data.ok) {
        showToast("安装成功: " + tool + "@" + version, "success");
        // Refresh current page
        refreshCurrentPage();
    } else {
        showToast("安装失败: " + (data.error || "未知错误"), "error");
    }
}

async function activateTool(tool, version) {
    if (!version) {
        var select = document.getElementById("ver-" + tool);
        if (select) {
            version = select.value;
        }
    }
    if (!version) {
        showToast("请选择要激活的版本", "error");
        return;
    }

    var data = await apiCall("activate", "POST", { tool: tool, version: version });
    clearCache();

    if (data.ok) {
        showToast("已激活: " + tool + "@" + version, "success");
        refreshCurrentPage();
    } else {
        showToast("激活失败: " + (data.error || "未知错误"), "error");
    }
}

async function uninstallTool(tool, version) {
    if (!confirm("确定要卸载 " + tool + "@" + version + " 吗？")) {
        return;
    }

    var data = await apiCall("uninstall", "POST", { tool: tool, version: version });
    clearCache();

    if (data.ok) {
        showToast("已卸载: " + tool + "@" + version, "success");
        refreshCurrentPage();
    } else {
        showToast("卸载失败: " + (data.error || "未知错误"), "error");
    }
}

// ===== Portabilize =====
async function portabilizeTool(tool, path, version) {
    if (!confirm("确定要将 " + tool + " v" + version + " 便携化到魂晶管理目录吗？\n\n这将复制整个工具目录，可能需要一些时间。")) {
        return;
    }

    showToast("正在便携化 " + tool + "...", "info");
    var data = await apiCall("portabilize", "POST", {
        tool: tool,
        version: version,
        source_path: path
    });

    clearCache("installed");
    clearCache("tools");

    if (data.ok) {
        showToast("便携化成功: " + tool + "@" + version, "success");
        loadInstalled();
    } else {
        showToast("便携化失败: " + (data.error || "未知错误"), "error");
    }
}

// ===== Delete System Tool =====
async function deleteSystemTool(key, path) {
    var msg = "⚠️ 危险操作：卸载删除系统环境 \"" + key + "\"\n\n" +
        "可执行文件路径：" + path + "\n\n" +
        "这将从磁盘上永久删除该环境的整个安装目录，不可恢复！\n" +
        "若该工具正在运行，删除会失败。\n\n" +
        "建议删除前先点击\"便携化\"备份到魂晶管理目录。\n\n" +
        "确定要继续删除吗？";
    if (!confirm(msg)) {
        return;
    }

    showToast("正在删除 " + key + " ...", "info");
    var data = await apiCall("system/delete", "POST", { tool: key, path: path });

    clearCache("installed");
    clearCache("detect");

    if (data.ok) {
        showToast("已删除 " + key + "：" + (data.deleted_path || ""), "success");
        refreshDetect();
    } else {
        showToast("删除失败: " + (data.error || "未知错误"), "error");
    }
}

// ===== Reinstall =====
async function reinstallTool(tool, version) {
    if (!confirm("确定要重装 " + tool + " v" + version + " 吗？\n\n这将先卸载再重新安装。")) {
        return;
    }

    showToast("正在卸载 " + tool + "...", "info");
    var uninstallData = await apiCall("uninstall", "POST", {tool: tool, version: version});

    if (!uninstallData.ok) {
        showToast("卸载失败: " + (uninstallData.error || "未知错误"), "error");
        return;
    }

    showToast("正在重新安装 " + tool + " v" + version + "...", "info");
    var installData = await apiCall("install", "POST", {tool: tool, version: version});

    clearCache("installed");
    clearCache("tools");

    if (installData.ok) {
        showToast("重装成功: " + tool + "@" + version, "success");
        loadInstalled();
    } else {
        showToast("重装失败: " + (installData.error || "未知错误"), "error");
    }
}

// ===== Environment Center: Refresh / Filter / Custom Tools =====
async function refreshDetect() {
    showToast("正在重新扫描系统环境...", "info");
    var data = await apiCall("detect?refresh=1");
    clearCache("installed");
    clearCache("detect");

    if (data.ok) {
        showToast("扫描完成", "success");
    } else {
        showToast("扫描失败: " + (data.error || "未知错误"), "error");
    }
    loadInstalled();
}

function filterEnvironments() {
    var input = document.getElementById("env-search");
    var keyword = (input ? input.value : "").trim().toLowerCase();
    var items = document.querySelectorAll("#installed-list [data-search]");
    items.forEach(function(el) {
        var text = el.getAttribute("data-search") || "";
        if (!keyword || text.indexOf(keyword) !== -1) {
            el.style.display = "";
        } else {
            el.style.display = "none";
        }
    });
}

function showCustomDialog(id) {
    var title = document.getElementById("custom-modal-title");
    document.getElementById("custom-id").value = "";
    document.getElementById("custom-name").value = "";
    document.getElementById("custom-path").value = "";
    document.getElementById("custom-version").value = "";
    document.getElementById("custom-note").value = "";

    if (id) {
        var tool = null;
        customToolsData.forEach(function(t) {
            if (String(t.id) === String(id)) tool = t;
        });
        if (!tool) {
            showToast("未找到该自定义工具", "error");
            return;
        }
        title.textContent = "编辑自定义工具";
        document.getElementById("custom-id").value = tool.id;
        document.getElementById("custom-name").value = tool.name || "";
        document.getElementById("custom-path").value = tool.path || "";
        document.getElementById("custom-version").value = tool.version || "";
        document.getElementById("custom-note").value = tool.note || "";
    } else {
        title.textContent = "添加自定义工具";
    }

    document.getElementById("custom-modal").style.display = "flex";
}

function hideCustomDialog() {
    document.getElementById("custom-modal").style.display = "none";
}

async function submitCustomTool() {
    var id = document.getElementById("custom-id").value.trim();
    var name = document.getElementById("custom-name").value.trim();
    var path = document.getElementById("custom-path").value.trim();
    var version = document.getElementById("custom-version").value.trim();
    var note = document.getElementById("custom-note").value.trim();

    if (!name || !path) {
        showToast("名称和路径为必填项", "error");
        return;
    }

    var data;
    if (id) {
        data = await apiCall("custom/update", "POST", { id: id, name: name, path: path, version: version, note: note });
    } else {
        data = await apiCall("custom/add", "POST", { name: name, path: path, version: version, note: note });
    }

    if (data.ok) {
        hideCustomDialog();
        showToast(id ? "自定义工具已更新: " + name : "自定义工具已添加: " + name, "success");
        loadInstalled();
    } else {
        showToast("保存失败: " + (data.error || "未知错误"), "error");
    }
}

async function deleteCustomTool(id, name) {
    if (!confirm('确定删除自定义工具 "' + name + '" 吗？\n\n仅移除注册记录，不会删除实际文件。')) {
        return;
    }

    var data = await apiCall("custom/delete", "POST", { id: id });

    if (data.ok) {
        showToast("已删除自定义工具: " + name, "success");
        loadInstalled();
    } else {
        showToast("删除失败: " + (data.error || "未知错误"), "error");
    }
}

// ===== Helpers =====
function refreshCurrentPage() {
    var activePage = document.querySelector(".nav-item.active");
    if (activePage) {
        var page = activePage.getAttribute("data-page");
        switch (page) {
            case "dashboard": loadDashboard(); break;
            case "tools": loadTools(); break;
            case "installed": loadInstalled(); break;
        }
    }
}

function escapeHtml(str) {
    if (!str) return "";
    str = String(str);
    return str
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#39;");
}

function formatTime(isoStr) {
    if (!isoStr) return "-";
    try {
        var d = new Date(isoStr);
        var year = d.getFullYear();
        var month = String(d.getMonth() + 1).padStart(2, "0");
        var day = String(d.getDate()).padStart(2, "0");
        var hour = String(d.getHours()).padStart(2, "0");
        var min = String(d.getMinutes()).padStart(2, "0");
        return year + "-" + month + "-" + day + " " + hour + ":" + min;
    } catch (e) {
        return isoStr;
    }
}

function formatTimeAgo(val) {
    if (!val) return "";
    try {
        var d = typeof val === "number" ? new Date(val * 1000) : new Date(val);
        var diff = Date.now() - d.getTime();
        if (isNaN(diff) || diff < 0) diff = 0;
        var minutes = Math.floor(diff / 60000);
        if (minutes < 1) return "刚刚";
        if (minutes < 60) return minutes + " 分钟前";
        var hours = Math.floor(minutes / 60);
        if (hours < 24) return hours + " 小时前";
        return Math.floor(hours / 24) + " 天前";
    } catch (e) {
        return val;
    }
}

// ===== Initialize =====
document.addEventListener("DOMContentLoaded", function() {
    loadDashboard();
});
