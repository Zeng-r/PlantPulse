# CodeGraph - 语义级代码地图

## 简介
CodeGraph 是一个本地语义代码知识图谱工具，旨在提高 AI 编码效率。它通过预先索引代码库，为 AI 提供全局视野，显著减少文件搜索和读取的次数。

## 核心功能
- **语义搜索**：超越关键词，理解代码结构。
- **调用链追踪**：快速查找函数、类的调用者和被调用者。
- **全局视野**：无需逐个读取文件即可理解项目整体架构。
- **成本优化**：减少约 70% 的工具调用和 35% 的 Token 消耗。

## 使用说明
该插件已通过 `npm` 安装并初始化。

### 常用命令
- `npx codegraph index`：重新索引整个项目。
- `npx codegraph sync`：同步自上次索引以来的更改。
- `npx codegraph status`：查看当前索引状态。

### 数据存储
索引数据存储在项目根目录的 `.codegraph/` 文件夹中。

## 触发场景
- 当需要理解大型代码库的结构时。
- 追踪复杂的函数调用关系或影响分析。
- 寻找特定符号（Symbol）的所有引用。

---
*项目地址：[github.com/colbymchenry/codegraph](https://github.com/colbymchenry/codegraph)*
