# PDF fonts

The PDF uses Noto Sans Regular (11 pt body) and Bold. Regional, script and symbol fallbacks cover the December sample. The renderer embeds subsets. The existing emoji filter still applies. Review any missing code point warnings before publication.

[Checksums and pinned sources](checksums.sha256) lists SHA-256, local filename and upstream URL. The ten bundled files come from [Noto fonts](noto-fonts-OFL.txt). The first PDF build downloads SC.ttf and KR.ttf from [Noto CJK](noto-cjk-OFL.txt) after which builds work offline. See [copyright notices](COPYRIGHT.txt). These fonts are under SIL OFL 1.1 and are separate from the software license.

Run `python -m modules.font_assets --download` once from the project root to prepare an offline installation. Both CJK files are cached here, excluded from Git and verified before loading. To migrate an offline machine, copy those two files from a verified installation and run `python -m modules.font_assets`. Replace a damaged cache only with matching original bytes.

For upgrades, review the source revision, copyright notices and licenses together. Run `python -m unittest discover -s tests`. Do not copy fonts from a system installation.
