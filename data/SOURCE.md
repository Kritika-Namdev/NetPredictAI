# Dataset Source: PL-Causes-NS3 (PLCauses-NS3 / ML-FGA)

## Metadata
- **Dataset Title**: PL-CausesNS3-50k / ML-FGA ns-3 Packet Loss Causes Dataset
- **Paper Title**: ML-FGA: A Machine Learning Framework for Fine-Grained Analysis of Packet Loss Causes in MANETs and IoT Networks
- **Authors**: Muhammad Saleem Khan, Taimur Shahzad, Muhammad Sharif, Muhammad Ali Iqbal, Soo Kyun Kim
- **Affiliations**: Department of Computer Science, COMSATS University Islamabad, Attock Campus; Korea University
- **Repository URL**: [https://github.com/saleemmarwat/PL-Causes-ns3-dataset](https://github.com/saleemmarwat/PL-Causes-ns3-dataset)
- **IEEE DataPort URL**: [https://ieee-dataport.org/documents/pl-causesns3-50k](https://ieee-dataport.org/documents/pl-causesns3-50k)
- **DOI**: [10.21227/86dj-xd45](https://doi.org/10.21227/86dj-xd45)
- **Download URL**: `https://raw.githubusercontent.com/saleemmarwat/PL-Causes-ns3-dataset/main/ns3_like_packet_loss_causes_v1_50k.csv`
- **Saved File Path**: `data/raw/window_labeled.csv`
- **Download Date**: 2026-11-02
- **File Format**: CSV (Comma-Separated Values)
- **File Size**: 12,970,034 bytes (~12.37 MB)
- **SHA-256 Hash**: `24471c7326766c6e21180ae56ab8b8682ece761870100400a1435c2129067abe`
- **License**: Dataset released under IEEE DataPort Terms of Use / Open Access; Code under MIT License

## Dataset Characteristics
- **Total Records**: 50,000 1-second temporal windows
- **Number of Columns**: 46 features
- **Simulation Tool**: NS-3.45 (Network Simulator 3)
- **Time Step ($dt$)**: 1.0 second per window
- **Key Metrics Available**:
  - **Latency/Delay**: `delay_ms`
  - **Jitter**: `jitter_ms`
  - **Throughput / Packet Rate**: `pps`, `packet_size_bytes`, `mac_tx_attempts`, `mac_tx_success`, `rx_success`
  - **Packet Loss / Delivery**: `PRR` (Packet Reception Ratio: $1 - \text{loss}$), `loss_occurred`
  - **Queue Dynamics**: `queue_len_norm` (normalized queue length $[0, 1]$), `queue_drops`
  - **Retransmissions**: `mac_retries`
  - **Signal / RF**: `snr_db`, `rssi_dbm`, `noise_floor_dbm`, `channel_busy_ratio`
  - **Ground Truth Labels**: `cause_label` (classes: `benign`, `congestion`, `mobility`, `interference`, `malicious`), `drop_reason`

## Citation
```bibtex
@article{khan2026mlfga,
  title={ML-FGA: A Machine Learning Framework for Fine-Grained Analysis of Packet Loss Causes in MANETs and IoT Networks},
  author={Khan, Muhammad Saleem and Shahzad, Taimur and Sharif, Muhammad and Iqbal, Muhammad Ali and Kim, Soo Kyun},
  journal={IEEE Access},
  year={2026},
  doi={10.1109/ACCESS.2026.0000000}
}

@misc{khan2025plcausesns3,
  title={PL-CausesNS3-50k},
  author={Khan, Muhammad Saleem},
  year={2025},
  publisher={IEEE DataPort},
  doi={10.21227/86dj-xd45},
  url={https://ieee-dataport.org/documents/pl-causesns3-50k}
}
```
