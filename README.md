# 软件依赖发布审查

发布前比较两份依赖清单。即使某个包是其他依赖间接引入的，程序也会检查它的许可证和批准记录。

## 第一次打开

发布前查看引入了哪些第三方包，审批是否还有效。 同一个间接依赖在批准期内可放行，过期后会阻断。换成符合规则的包，复查通过。

在仓库目录先运行这条命令。

~~~sh
python test_review.py
~~~

[查看完整运行步骤](#运行)

## 这版新增的业务处理

- 读取本地 CycloneDX JSON 的常用字段，按依赖图判断直接依赖和间接依赖。未建立关联的组件单列复核。
- 按软件包标识比较版本、许可证、范围和关系。依赖有环也能完成遍历，未知引用会报错。
- 临时批准绑定软件包、版本、许可证、审批单和到期日。到期当天失效。
- 输出 PASS、REVIEW 或 BLOCK 并生成 JSON 报告。`--enforce` 模式下，后两种返回退出码 2，输入错误返回 1。

样例政策是虚构团队的规则。许可证表达式或未识别的许可必须复核。项目读取离线清单，没有漏洞利用或在线探测流程。

## 运行

需要 Python 3.10+，只使用标准库。

```sh
python test_review.py
python review.py --before examples/baseline.json --after examples/candidate.json --policy examples/policy.json --as-of 2026-12-01 --out report.json --enforce
```

候选版带有一个许可未通过的间接依赖，审批已过期，得到 BLOCK。把 `--as-of` 改成 `2026-11-27` 可以看批准有效时的结果。保持原日期，把 `--after` 改成 `examples/accepted.json`，替换后的版本会通过。

参考 GitHub 软件供应链的依赖和许可证审查，以及 CycloneDX 清单结构。 [GitHub 供应链实践](https://github.com/security/advanced-security/software-supply-chain) · [CycloneDX 指南](https://cyclonedx.org/guides/OWASP_CycloneDX-Authoritative-Guide-to-SBOM-en.pdf)
