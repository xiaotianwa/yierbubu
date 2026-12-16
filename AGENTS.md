# 项目协作

- 本项目的 GitHub 仓库为 https://github.com/xiaotianwa/yierbubu.git，默认分支为 `main`。
- 每次开发完成后，检查本次改动、运行相应验证，提交并推送到该仓库。除非用户指定其他分支，默认同步到 `origin/main`。保留远端历史，不强制推送。推送后核对远端提交。
- 同步源码、测试、依赖、打包脚本、项目文档和运行所需素材。虚拟环境、临时文件、本机配置、凭据和打包输出不进源码提交。
- 在 Windows 项目根目录运行 `.\.venv\Scripts\python.exe -m unittest discover -s tests -v`。构建及运行方法见 README.md。
