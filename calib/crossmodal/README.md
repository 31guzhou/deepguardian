# 跨模态标定表（provenance）

| 源 | 状态 | 类型 | n | 来源 |
|---|---|---|---|---|
| image_channel | 未标定 | none | 0 |  |
| video_frames | 未标定 | none | 0 |  |
| face_vit | 已标定 | platt | 200 | 公开人脸集 face_test_00.parquet（label names=['Fake', 'Real']；n_real=100/n_fake=100；可能与模型训练集重叠，标定只解决跨源可比） |
| av_sync | 已标定 | platt | 160 | 合成 A/V 协议 av_sync_synthetic_v1（非真实视频） |
| audio_dup | 未标定 | none | 0 |  |
| audio_ssl | 未标定 | none | 0 |  |
| video_temporal | 已标定 | platt | 160 | 合成时序协议 temporal_synthetic_v1（非真实视频） |
| text_dup | 未标定 | none | 0 |  |

生成：`python scripts/calibrate_independent.py ...`（见 docs/MULTIMODAL.md §10.4）
说明：Platt 表 p=P(篡改|分)；face_vit 用公开数据集，av_sync/video_temporal 用合成协议；标定集 AUC≤0.6 的源拒绝建表。
未标定的源（image_channel、video_frames、audio_dup、audio_ssl、text_dup）在仲裁里只 report_only。
