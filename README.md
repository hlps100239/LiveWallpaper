# Live Wallpaper 3D

**繁體中文** | [English](README.en.md)

用 Claude Code 把你的車做成**寫實 3D 動態桌布**：照原廠規格配色的車、隨風飄動頭髮的駕駛、雨後黃昏的海岸公路，加上宣傳片式的空拍環繞運鏡。整段 32 秒無縫循環，做完自動套用到每一個螢幕，另外附一份手機直立版。

<p align="center"><img src="docs/media/preview.webp" alt="動態預覽：雨後黃昏海岸公路上的 911 Targa 4 GTS" width="800"></p>

https://github.com/user-attachments/assets/5fec76a0-9aa2-4e97-9fd0-a8b758823ec8

> 上面是本套 skill 實際做出的成品（2027 Porsche 911 Targa 4 GTS，Viola Metallic），2560×1440、30 fps。完整影片與可直接套用的 Lively 桌布在 [Releases](https://github.com/hlps100239/LiveWallpaper/releases) 下載。

---

## 這是什麼

一包 [Claude Code](https://claude.com/claude-code) skill（plugin），內含 7 個分工明確的 skill 和一整套經過實戰驗證的 Blender 腳本。你只要告訴 Claude「把我的車做成 3D 動態桌布」，它就會依照這套流程：

1. 問清楚你的車（年份、車型、車色、輪框、卡鉗、內裝、敞篷開或關）和想要的氛圍
2. 在專案資料夾內安裝 Blender、ffmpeg，下載 Poly Haven 免費素材
3. 由你在自己的瀏覽器登入 Sketchfab，下載車模（和駕駛模型）
4. 把車模修成你的規格：車漆、卡鉗、碟盤、玻璃、真的會反射的後照鏡、車燈、內裝、雨後水珠
5. 建出可無限循環的 3D 世界：濕路、護欄、海、浪花、礁石、草坡、遠山、夕陽、空氣透視
6. 讓專業掃描的真人駕駛握著方向盤，頭髮和襯衫隨風飄動
7. 先算測試畫面給你看，確認後在背景算完整的 960 格（可隨時暫停，例如你要玩遊戲時）
8. 檢查循環接縫、逐格看縮圖總表、壓成影片，套用到所有螢幕，再做手機直立版

**完全是真的 3D**，不是 AI 生成影片（車子會變形、字會糊），也不是一張圖配會動的背景（2.5D）。

## 成品

| | |
| --- | --- |
| ![主畫面](docs/images/hero.jpg) | ![駕駛](docs/images/driver.jpg) |
| 夕陽在海面拉出金光，車身與濕路都有反射 | 專業掃描的駕駛：墨鏡、安全帶、自然的握盤姿勢 |
| ![後照鏡](docs/images/mirrors.jpg) | ![浪花與礁石](docs/images/shore.jpg) |
| 後照鏡與車內後視鏡真的照得到東西 | 會循環的海浪、浪花打在濕的礁石上 |

**頭髮隨風飄動**（同一個角度的四個時間點）：

<img src="docs/images/hair-wind.jpg" alt="頭髮在四個時間點的變化" width="600">

**整段循環**（每 80 格抽一張，一圈環繞運鏡：車尾 → 側面 → 車頭 → 另一側 → 車尾）：

![循環縮圖總表](docs/images/loop-sheet.jpg)

**手機直立版**（1080×1920，同一段循環重新取景）：

![手機版縮圖](docs/images/phone-sheet.jpg)

## 開發歷程

這套流程是經過五次被打槍、逐條修正後才定下來的：

| 版本 | 畫面 | 被打槍的原因 |
| --- | --- | --- |
| 2.5D | ![](docs/images/evolution/v1.jpg) | 「就像一張圖片配一張會動的背景」、太亮 |
| 3D 雨夜 | ![](docs/images/evolution/r1.jpg) | 路燈太密、暖色、雨斜著下、路面和車太乾、鏡頭晃到頭暈 |
| 3D 雨後 | ![](docs/images/evolution/r2.jpg) | 輪胎水霧像煙、遠方路面閃爍、水珠像雜訊、輪框看起來是歪的 |
| 雨後夜景 | ![](docs/images/evolution/r3.jpg) | 只有樹很陰森、天空像畫的、空車很怪、沒有速度感 |
| 黃昏 + 駕駛 | ![](docs/images/evolution/r4.jpg) | 手腕角度怪、頭髮衣服不會動、後照鏡是銀色板子、像濕地 |
| **海岸公路（最終）** | ![](docs/images/evolution/r5.jpg) | ✔ |

每一次被打槍的原因和解法都寫進了 skill（`reference/quality-bar.md`、`reference/troubleshooting.md`），新做的桌布一開始就避開這些坑。

## 需求

| 項目 | 說明 |
| --- | --- |
| Claude Code | 桌面版或 CLI 皆可 |
| 顯示卡 | 建議 NVIDIA RTX、8 GB 顯存以上（AMD / Apple / Intel 也能跑 Cycles；只用 CPU 約慢 7 倍） |
| 系統 | 算圖任何系統都行；套用桌布用的 [Lively Wallpaper](https://www.rocksdanister.com/lively/) 只支援 Windows |
| 硬碟 | 每個專案約 9 GB（素材、場景檔、逐格畫面） |
| 時間 | RTX 3080 上每格約 40 秒，整段約 11 小時；手機版約 7.5 小時。可隨時暫停接續 |
| 帳號 | 免費的 Sketchfab 帳號（下載車模與人物用，由你自己登入） |

## 安裝

在 Claude Code 裡輸入：

```
/plugin marketplace add hlps100239/LiveWallpaper
/plugin install live-wallpaper@livewallpaper
```

或手動安裝：把 `skills/` 底下的 7 個資料夾整個複製到 `~/.claude/skills/`（所有專案可用）或某個專案的 `.claude/skills/`。

## 使用教學

1. **開一個空資料夾**，在那裡開啟 Claude Code。
2. **說出需求**，越具體越好，例如：
   > 幫我把我的車做成 3D 動態桌布。車子是 2024 BMW M4 Competition Coupe，Isle of Man Green，黑色輪框、紅色卡鉗、黑色內裝。我有三個 2K 螢幕，也要手機版。
   
   有原廠配置單（PDF）就一起給它，車色、輪框、標誌都會照著對。
3. **回答它的問題**：氛圍（預設雨後黃昏海岸，也可以改時間、場景）、要不要駕駛、做好後能不能直接套用。
4. **同意下載**：它會先說明要下載什麼、從哪裡、多大（Blender 約 400 MB、場景素材約 320 MB）。
5. **下載車模**：它會打開 Sketchfab 頁面，由你自己登入、選「glTF Binary (.glb)」下載，它再把檔案放到正確位置。帳號密碼永遠由你輸入。
6. **看測試畫面**：它會先算幾張測試圖和縮圖總表給你看，不滿意就直接講，例如「車太暗」、「鏡頭太低」、「路燈太多」。
7. **正式算圖**：在背景算約半天。要玩遊戲時跟它說「先暫停」，它會停下並回報算到第幾格；說「可以繼續了」就從斷點接著算。
8. **完成**：它會檢查接縫與畫面、壓成影片、套用到所有螢幕，再做手機直立版，最後告訴你檔案放在哪。

想直接修改已經做好的桌布，也是一句話：「後照鏡照不到東西」、「換成夜景」、「駕駛的頭髮要飄」。

## Skill 一覽

| Skill | 負責 |
| --- | --- |
| `live-wallpaper` | 總流程、需求訪談、品質標準、專案範本（所有腳本） |
| `wallpaper-setup` | 安裝 Blender / ffmpeg / Lively、建立專案、下載素材、確認 GPU |
| `wallpaper-car` | 挑選車模、檢查材質與 UV、照規格修車（車漆、卡鉗、輪框軸心、鏡子、燈、內裝、水珠） |
| `wallpaper-world` | 無限循環的世界：捲動路段、週期貼圖、濕路、海、浪花、礁石、山、天空、太陽、霧氣 |
| `wallpaper-driver` | 專業掃描人物入座、握方向盤、手腕角度、墨鏡、安全帶、髮絲與風 |
| `wallpaper-render` | 環繞運鏡、測試圖、長時間算圖（暫停／續算）、接縫檢查、壓片、手機版 |
| `wallpaper-lively` | 打包 Lively 桌布、套用到所有螢幕、授權說明、交付資料夾 |

## 常見問題

**可以做其他車嗎？** 可以。Sketchfab 上找得到的車模都能用；`wallpaper-car` 會教 Claude 怎麼檢查新車模、找出車漆、玻璃、輪框、鏡子等材質，改成你的規格。我們用一台 BMW M4（G82）從空資料夾實測過一次：Claude 只靠這份 skill 就做到測試圖，實際工作約一小時，另外還有等下載和等回覆的時間；過程中遇到的問題已在 v1.0.1 修正。最花工夫的是車子本身，因為每個車模的零件命名和切法都不一樣。

**沒有 NVIDIA 顯示卡？** `gpu.py` 會自動選 CUDA / HIP（AMD）/ Metal（Apple）/ oneAPI（Intel），都沒有就用 CPU（很慢，可先降解析度或取樣數做草稿）。

**不用 Lively 可以嗎？** 可以。成品就是一般的 mp4，任何支援影片桌布的軟體（例如 Wallpaper Engine）或手機都能用。

**為什麼要算這麼久？** 每一格都是完整的光線追蹤（反射、折射、景深外的空氣透視、動態模糊），這是寫實感的來源。草稿可以先用一半解析度。

## 授權與致謝

- 本 repo 的程式碼與文件：[MIT License](LICENSE)，© 2026 hlps100239。
- 範例成品（圖片、影片、Releases 中的桌布）用到 Ddiaz Design 的車模（CC BY-NC-SA 4.0），因此範例成品同樣以 **CC BY-NC-SA 4.0** 授權，僅限非商業使用。
- 第三方素材的完整清單見 [CREDITS.md](CREDITS.md)。本 repo 不包含任何第三方模型檔，使用者需自行從原始網站下載。
- 車廠名稱與標誌屬於各自的權利人；範例是愛好者作品，與車廠無關。

作者：[hlps100239](https://github.com/hlps100239)
