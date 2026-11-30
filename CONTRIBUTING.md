# 参与维护 / Contributing

见薇知著由 AstraWei Open Source (aster-prog) 持续维护。欢迎提交可复现的缺陷、规则勘误、测试与功能改进。 / Jianwei Zhizhu is actively maintained by AstraWei Open Source (aster-prog). Contributions with reproducible evidence are welcome.

## 提交流程 / Pull request workflow

1. 从最新 `main` 建立独立分支；一个 PR 处理一个可核查的问题。 / Branch from current `main` and keep each PR focused.
2. 在 PR 中交代问题、改动、法源与生效日期（如涉及法律规则），以及受影响的技能、脚本或 Schema。 / Explain the issue, change, primary authority and effective date where relevant.
3. 使用合成输入补齐必要回归测试，运行下列命令，再提交 PR。 / Add a synthetic regression case, run the checks below, then open a PR.
4. 维护者核对来源、隐私及 CI 结果后审阅与合并。 / Maintainers review sources, privacy and CI before merging.

```sh
python3 -m pip install -r requirements.txt
python3 scripts/privacy_check.py
JWZ_OFFICIAL_FETCH_MODE=OFFLINE_EXPLICIT python3 -m unittest discover -s tests -p 'test_*.py' -q
```

## 隐私与法源 / Privacy and legal sources

所有提交的测试用例、Issue 复现样例、代码注释与 PR 描述仅可使用纯合成数据或充分脱敏的公开指导案例。严禁提交真实案件当事人姓名、企业名、证件号、手机号、住址、真实案号、未公开卷宗、附件、截图、密钥或个人邮箱。公开材料仍须核对授权和引用范围。 / Use only synthetic data or sufficiently redacted public guiding cases. Never submit private case material or identifying details, attachments, secrets or personal email addresses.

涉及规范或裁判命题，请提供可回查的公开原始来源、准确条款及效力日期；说明相反观点和适用边界。 / Cite a traceable primary source, exact provision and effective date, and describe the opposing view and scope.

安全或隐私误提交请按 [SECURITY.md](SECURITY.md) 的私密渠道报告，不要先发公开 Issue。 / Report security or accidental disclosure privately under the security policy.
