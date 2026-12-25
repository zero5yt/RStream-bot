# Telegram Stream Bot

Mag-upload sa storage channel, magre-reply ang bot ng stream link at direct download link.

## 1. Kunin ang mga kailangan
- API_ID at API_HASH: https://my.telegram.org > API development tools
- BOT_TOKEN: @BotFather > /newbot
- Storage channel: gumawa ng private channel, idagdag ang bot bilang admin (may "Post Messages")
- CHANNEL_ID: i-copy ang link ng isang post sa channel (t.me/c/1234567890/5),
  tapos lagyan ng -100 sa unahan ng gitnang numero: -1001234567890
- SECRET: kahit anong mahabang random na text

## 2. Deploy sa Railway
1. I-upload ang folder na ito sa isang private GitHub repo.
2. Railway > New Project > Deploy from GitHub repo.
3. Sa Variables tab, ilagay ang limang variable sa .env.example.
4. Settings > Networking > Generate Domain. Kung tanungin ang port, 8080.
5. Redeploy para mabasa ng bot ang domain.

## Paalala
- Nagpe-play sa browser ang MP4 na H.264 video at AAC audio. Ang MKV o HEVC ay
  maaaring ma-download pero hindi mag-play; i-convert muna bago i-upload.
- Lahat ng video na dadaan sa link ay binibilang sa outbound bandwidth ng Railway.
- Ang sinumang may link ay makaka-access. Para mawalan ng bisa ang isang link,
  burahin ang post. Para sa lahat ng link, palitan ang SECRET.
- Mga file na may karapatan kang i-share lang ang i-upload.
