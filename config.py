from dataclasses import dataclass

#imutable
@dataclass(frozen=True, slots=True)
class FixConfig:
    host: str
    port: int
    sender_comp_id: str
    target_comp_id: str
    begin_string: str = "FIX.4.4"
    heartbeat_interval: int = 30
    reconnect_interval: float = 5.0
    max_reconnect_interval: float = 60.0
    connect_timeout: float = 10.0
    read_chunk_size: int = 4096
    reset_seq_num_on_logon: bool = False

    def __post_init__(self) -> None:
        if not 1 <= self.port <= 65535:
            raise ValueError(f"port must be between 1 and 65535, got {self.port}")
        if self.heartbeat_interval <= 0:
            raise ValueError(f"heartbeat interval must be greater than 0, got {self.heartbeat_interval}")
        if not self.sender_comp_id and not self.target_comp_id:
            raise ValueError(f"sender_comp_id and target_comp_id cannot be None")
        if self.sender_comp_id == self.target_comp_id:
            raise ValueError(f"sender_comp_id and target_comp_id cannot be the same")

