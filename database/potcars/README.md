# Local POTCAR libraries / 本地赝势库

Copy your own VASP potential libraries here, keeping each version separate and
preserving the original potential directories. Example layout:

将自己的 VASP 赝势库复制到这里。不同版本分开存放，保留原有赝势子目录，例如：

```text
database/potcars/
├── potpaw_PBE.54/
│   ├── H/POTCAR
│   └── Fe_pv/POTCAR
└── potpaw_PBE.64/
    ├── H/POTCAR
    └── Fe_pv/POTCAR
```

These version names are examples, not pre-created or verified libraries.
Only this README is tracked by Git; local libraries are ignored.
Flat `database/potcars/Fe_pv/POTCAR` layouts also work. Run `p4v pp` in a
calculation directory to assemble from POSCAR. Local `.p4vasp-library.json` labels
are also ignored. See [the POTCAR guide](../../doc/potcar-zh.md).

上述版本名仅为示例，目录尚未预建，赝势内容尚未核验。
Git 只跟踪本说明，本目录中的本地赝势库均被忽略。
也支持 `database/potcars/Fe_pv/POTCAR` 平铺布局。在计算目录运行 `p4v pp` 即可按 POSCAR 顺序生成。
库内可选 `.p4vasp-library.json` 版本标签也被忽略；版本和图形界面用法见上述指南。
