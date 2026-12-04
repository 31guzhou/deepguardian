# 跨模态标定表（provenance）

| 源 | 状态 | 类型 | n | 来源 |
|---|---|---|---|---|
| image_channel | 未标定 | none | 0 |  |
| video_frames | 未标定 | none | 0 |  |
| face_vit | 未标定 | none | 0 |  |
| av_sync | 已标定 | platt | 160 | 合成 A/V 协议 av_sync_synthetic_v1（非真实视频） |
| audio_dup | 未标定 | none | 0 |  |
| audio_ssl | 未标定 | none | 0 |  |
| video_temporal | 已标定 | platt | 160 | 合成时序协议 temporal_synthetic_v1（非真实视频） |
| text_dup | 未标定 | none | 0 |  |

生成：`python scripts/calibrate_independent.py ...`（见 docs/MULTIMODAL.md §10.4）
说明：Platt 表 p=P(篡改|分)；人脸/音频用公开数据集，av_sync 用合成协议。
未标定的源（如 video_temporal、image_channel）在仲裁里只 report_only。
