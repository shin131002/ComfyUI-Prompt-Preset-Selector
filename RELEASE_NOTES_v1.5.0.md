# v1.5.0 — YAML Keys for `__name__` Wildcards

## Release notes (English)

Plain `__name__` wildcards can now reference YAML keys, the way ComfyUI-Impact-Pack wildcards work. Preset files written in Impact Pack style — whose entries reference each other with plain `__key__` — now expand as written, without rewriting them into the `{__key__}` form.

### Added

- **YAML key fallback for plain wildcards** (all wildcard-capable nodes): when `__name__` has no matching `.txt` file, the name is looked up as a YAML key in the selected preset file. For the Multi-File and Folder nodes, the merged YAML data of all their files is used
  - References inside the referenced content are expanded as well, and `selection_mode` (including Sequential cycling) applies to YAML-sourced picks just as it does to files
  - The additional text field resolves names the same way
- **`wildcard_priority` widget** (all wildcard-capable nodes): chooses the winner when a name exists both as a `.txt` file and as a YAML key
  - `file_first` (default): file wins, YAML key is the fallback
  - `yaml_first`: YAML key wins, file is the fallback
  - When both sources exist, a console warning names the file and the winning source (once per name and setting, so it does not repeat on every run)
- **Path-style key resolution**: `__hair/color__` and `{__hair/color__}` walk the YAML nesting segment by segment, starting from the top level or from the first matching anchor key

### Changed

- A path-style name that cannot be resolved no longer falls back to a same-named key in a different branch; it stays as literal text with a "not found" warning, so a wrong value is never substituted silently
- YAML files are re-read when they change (modification time and size are checked on every lookup, for both successful and failed loads), so editing a preset YAML refreshes key lookups without restarting ComfyUI. A broken YAML reports its parse error once per change instead of on every run

### Compatibility

- **Behaviour change**: a `__name__` with no matching `.txt` file used to stay in the output as literal text. If the selected YAML has a key with that name, its content is now used instead. If you relied on passing `__name__` through to a later node (such as Impact Pack's own wildcard processing), check your workflows
- `wildcard_priority` is an optional input placed after the v1.4.0 common widgets (`enable_additional_text`, `additional_text`, `strength`), so saved workflows load with exactly the same widget values as before; the new widget takes its default. API-format prompts from before v1.5.0 run unchanged
- Names that exist only as files, and `{__key__}` references to non-path keys, expand exactly as before

---

## リリースノート（日本語）

素の`__name__`でYAMLキーも参照できるようになりました。ComfyUI-Impact-Packのワイルドカードと同じ動きです。Impact Pack形式で書かれたプリセット（項目同士が素の`__key__`で参照し合うもの）が、`{__key__}`形式へ書き換えなくても、そのまま展開できるようになります。

### 追加

- **素のワイルドカードのYAMLキーへのフォールバック**（ワイルドカード対応の全ノード）：`__name__`に対応する`.txt`ファイルがない場合、選択中のプリセットファイルにある同名のYAMLキーを探します。Multi-File版・Folder版では、全ファイルのYAMLを統合したデータが対象です
  - 参照先の内容に含まれる参照も展開され、YAMLから選んだ場合も`selection_mode`（Sequentialの巡回を含む）がファイルの場合と同じように効きます
  - 追加テキスト欄の名前も同じ方法で解決します
- **`wildcard_priority`ウィジェット**（ワイルドカード対応の全ノード）：名前が`.txt`ファイルとYAMLキーの両方にある場合に、どちらを使うか決めます
  - `file_first`（デフォルト）: ファイルが優先し、YAMLキーはフォールバック
  - `yaml_first`: YAMLキーが優先し、ファイルはフォールバック
  - 両方に存在する場合は、対象ファイルとどちらを使ったかをコンソールに警告します（同じ名前・設定では1回だけ。実行のたびには出ません）
- **パス形式のキー解決**：`__hair/color__`と`{__hair/color__}`は、YAMLの入れ子を区切りごとにたどります（トップレベルから、なければ最初に見つかった同名の起点から）

### 変更

- パス形式の名前がたどれない場合に、別の枝にある同名キーを拾うのをやめました。文字列のまま残して「見つからない」警告を出すので、違う値が黙って入ることはありません
- YAMLファイルは変更されると読み直されます（成功・失敗どちらの読み込みでも、参照のたびに更新時刻とサイズを照合）。ComfyUIを再起動しなくても、プリセットYAMLの編集がキー参照に反映されます。壊れたYAMLの解析エラーは、変更ごとに1回だけ出ます

### 互換性

- **挙動変更**：対応する`.txt`がない`__name__`は、これまで文字列のまま出力に残っていました。今回からは、選択中のYAMLに同名のキーがあればその内容に置き換わります。`__name__`を後段のノード（Impact Pack自身のワイルドカード処理など）へ渡す前提のワークフローでは、確認してください
- `wildcard_priority`はoptional入力で、v1.4.0の共通ウィジェット（`enable_additional_text`、`additional_text`、`strength`）の後ろに置きました。保存済みワークフローのウィジェット値はこれまでどおりに読み込まれ、新しいウィジェットにはデフォルトが入ります。v1.5.0以前のAPI形式プロンプトもそのまま動きます
- ファイルだけに存在する名前と、パス形式でない`{__key__}`参照の展開結果は、以前と変わりません
