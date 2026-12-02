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
Automatic scanning and POTCAR generation are not implemented yet.

上述版本名仅为示例，目录尚未预建，赝势内容尚未核验。
Git 只跟踪本说明，本目录中的本地赝势库均被忽略。
自动扫描和 POTCAR 生成功能尚未实现。
