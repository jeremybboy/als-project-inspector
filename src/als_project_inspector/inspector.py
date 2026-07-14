from __future__ import annotations

import gzip
import hashlib
import time
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable

SCHEMA_VERSION = "0.1.0"

AUDIO_EXTENSIONS = {
    ".aac",
    ".aif",
    ".aiff",
    ".flac",
    ".m4a",
    ".mp3",
    ".ogg",
    ".wav",
    ".wave",
}

ABLETON_PRESET_EXTENSIONS = {
    ".adv",
    ".adg",
    ".alc",
    ".alp",
    ".amxd",
}

LIMITATIONS = [
    "This is an extraction from saved Ableton project files on disk.",
    "It does not prove live edit timing or user intent.",
    "It does not prove final rendered audio causality.",
    "It does not inspect hidden third-party plugin internals.",
    "Ableton does not publish a stable .als schema, so fields may vary by Live version.",
]


@dataclass(frozen=True)
class FileReference:
    path: str
    reference_type: str
    category: str

    def to_json(self) -> dict[str, str]:
        return {
            "path": self.path,
            "reference_type": self.reference_type,
            "category": self.category,
        }


@dataclass(frozen=True)
class ClipInfo:
    name: str
    clip_type: str
    position_beats: float
    length_beats: float
    file_reference: str
    warp_on: bool

    def to_json(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "type": self.clip_type,
            "position_beats": self.position_beats,
            "length_beats": self.length_beats,
            "file_reference": self.file_reference,
            "warp_on": self.warp_on,
        }


@dataclass(frozen=True)
class DeviceInfo:
    name: str
    device_type: str
    preset_name: str

    def to_json(self) -> dict[str, str]:
        return {
            "name": self.name,
            "type": self.device_type,
            "preset_name": self.preset_name,
        }


@dataclass(frozen=True)
class SendInfo:
    target: str
    level: float

    def to_json(self) -> dict[str, Any]:
        return {
            "target": self.target,
            "level": self.level,
        }


@dataclass(frozen=True)
class TrackInfo:
    index: int
    track_id: str
    name: str
    track_type: str
    devices: tuple[DeviceInfo, ...]
    file_references: tuple[FileReference, ...]
    clips: tuple[ClipInfo, ...]
    clip_slot_count: int
    automation_point_count: int
    midi_note_count: int
    group_id: str
    routing_input: str
    routing_output: str
    sends: tuple[SendInfo, ...]
    is_frozen: bool
    color_index: int

    @property
    def audio_references(self) -> tuple[FileReference, ...]:
        return tuple(ref for ref in self.file_references if ref.category == "audio")

    def to_json(self) -> dict[str, Any]:
        return {
            "index": self.index,
            "id": self.track_id,
            "name": self.name,
            "type": self.track_type,
            "color_index": self.color_index,
            "is_frozen": self.is_frozen,
            "clip_count": len(self.clips),
            "clip_slot_count": self.clip_slot_count,
            "midi_note_count": self.midi_note_count,
            "automation_point_count": self.automation_point_count,
            "routing": {
                "input": self.routing_input,
                "output": self.routing_output,
                "sends": [send.to_json() for send in self.sends],
            },
            "devices": [device.to_json() for device in self.devices],
            "audio_references": [ref.to_json() for ref in self.audio_references],
            "file_references": [ref.to_json() for ref in self.file_references],
            "clips": [clip.to_json() for clip in self.clips],
        }


@dataclass(frozen=True)
class ProjectSnapshot:
    project_path: str
    file_hash: str
    file_size_bytes: int
    track_count: int
    tracks: tuple[TrackInfo, ...]
    clip_count: int
    clip_slot_count: int
    clip_hashes: frozenset[str]
    device_chain_hashes: frozenset[str]
    automation_point_count: int
    midi_note_count: int
    file_references: tuple[FileReference, ...]
    transport_bpm: float
    transport_time_signature: tuple[int, int]
    transport_loop_on: bool
    transport_loop_range: tuple[float, float]
    locator_count: int

    @property
    def track_names(self) -> tuple[str, ...]:
        return tuple(track.name for track in self.tracks)

    @property
    def audio_references(self) -> tuple[FileReference, ...]:
        return tuple(ref for ref in self.file_references if ref.category == "audio")

    def to_json(self) -> dict[str, Any]:
        return {
            "schema_version": SCHEMA_VERSION,
            "claim_type": "saved_ableton_project_snapshot",
            "proof_level": "directly_observed_from_saved_project_file",
            "project_file": {
                "path": self.project_path,
                "sha256": self.file_hash,
                "size_bytes": self.file_size_bytes,
            },
            "summary": {
                "track_count": self.track_count,
                "clip_count": self.clip_count,
                "clip_slot_count": self.clip_slot_count,
                "audio_reference_count": len(self.audio_references),
                "file_reference_count": len(self.file_references),
                "midi_note_count": self.midi_note_count,
                "automation_point_count": self.automation_point_count,
                "bpm": self.transport_bpm,
                "time_signature": {
                    "numerator": self.transport_time_signature[0],
                    "denominator": self.transport_time_signature[1],
                },
                "loop_on": self.transport_loop_on,
                "loop_range_beats": {
                    "start": self.transport_loop_range[0],
                    "length": self.transport_loop_range[1],
                },
                "locator_count": self.locator_count,
            },
            "tracks": [track.to_json() for track in self.tracks],
            "audio_references": [ref.to_json() for ref in self.audio_references],
            "file_references": [ref.to_json() for ref in self.file_references],
            "limitations": LIMITATIONS,
        }


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def parse_als(path: Path) -> ET.Element:
    resolved = path.expanduser()
    if not resolved.exists():
        raise FileNotFoundError(resolved)
    with gzip.open(resolved, "rb") as handle:
        return ET.parse(handle).getroot()


def extract_snapshot(path: Path) -> ProjectSnapshot:
    resolved = path.expanduser().resolve()
    root = parse_als(resolved)
    live_set = root.find("LiveSet")
    if live_set is None:
        raise ValueError(f"No LiveSet element in {resolved}")

    tracks_el = live_set.find("Tracks")
    tracks: list[TrackInfo] = []
    clip_hashes: set[str] = set()
    device_hashes: set[str] = set()
    automation_count = 0
    midi_note_count = 0
    clip_count = 0
    clip_slot_count = 0

    if tracks_el is not None:
        for index, track_el in enumerate(tracks_el):
            track = _extract_track(index, track_el)
            tracks.append(track)
            clip_count += len(track.clips)
            clip_slot_count += track.clip_slot_count
            automation_count += track.automation_point_count
            midi_note_count += track.midi_note_count

            for clip in track.clips:
                clip_hashes.add(_stable_hash(clip.to_json()))
            for device_chain in track_el.iter("DeviceChain"):
                device_hashes.add(hashlib.sha256(ET.tostring(device_chain)).hexdigest()[:16])

    stat = resolved.stat()
    file_references = _unique_file_references(
        ref for track in tracks for ref in track.file_references
    )

    return ProjectSnapshot(
        project_path=str(resolved),
        file_hash=sha256_file(resolved),
        file_size_bytes=stat.st_size,
        track_count=len(tracks),
        tracks=tuple(tracks),
        clip_count=clip_count,
        clip_slot_count=clip_slot_count,
        clip_hashes=frozenset(clip_hashes),
        device_chain_hashes=frozenset(device_hashes),
        automation_point_count=automation_count,
        midi_note_count=midi_note_count,
        file_references=file_references,
        transport_bpm=_transport_bpm(live_set),
        transport_time_signature=_time_signature(live_set),
        transport_loop_on=_bool_value(live_set.find("Transport/LoopOn"), False),
        transport_loop_range=_loop_range(live_set),
        locator_count=sum(1 for _ in live_set.iter("Locator")),
    )


def extract_project(path: Path) -> dict[str, Any]:
    return extract_snapshot(path).to_json()


def extract_compact_project(path: Path) -> dict[str, Any]:
    snapshot = extract_snapshot(path)
    return {
        "schema_version": SCHEMA_VERSION,
        "claim_type": "saved_ableton_project_compact_summary",
        "proof_level": "directly_observed_from_saved_project_file",
        "project_file": {
            "path": snapshot.project_path,
            "sha256": snapshot.file_hash,
            "size_bytes": snapshot.file_size_bytes,
        },
        "summary": {
            "track_count": snapshot.track_count,
            "clip_count": snapshot.clip_count,
            "clip_slot_count": snapshot.clip_slot_count,
            "audio_reference_count": len(snapshot.audio_references),
            "file_reference_count": len(snapshot.file_references),
            "midi_note_count": snapshot.midi_note_count,
            "automation_point_count": snapshot.automation_point_count,
            "bpm": snapshot.transport_bpm,
            "time_signature": {
                "numerator": snapshot.transport_time_signature[0],
                "denominator": snapshot.transport_time_signature[1],
            },
            "loop_on": snapshot.transport_loop_on,
            "locator_count": snapshot.locator_count,
        },
        "tracks": [
            {
                "index": track.index,
                "name": track.name,
                "type": track.track_type,
                "clip_count": len(track.clips),
                "clip_slot_count": track.clip_slot_count,
                "midi_note_count": track.midi_note_count,
                "device_count": len(track.devices),
                "sample_origins": [ref.path for ref in track.audio_references],
            }
            for track in snapshot.tracks
        ],
        "limitations": LIMITATIONS,
    }


def diff_projects(before_path: Path, after_path: Path) -> dict[str, Any]:
    before = extract_snapshot(before_path)
    after = extract_snapshot(after_path)

    before_tracks = set(before.track_names)
    after_tracks = set(after.track_names)
    before_audio = {ref.path for ref in before.audio_references}
    after_audio = {ref.path for ref in after.audio_references}
    before_files = {ref.path for ref in before.file_references}
    after_files = {ref.path for ref in after.file_references}

    clips_added = len(after.clip_hashes - before.clip_hashes)
    clips_removed = len(before.clip_hashes - after.clip_hashes)

    return {
        "schema_version": SCHEMA_VERSION,
        "claim_type": "saved_ableton_project_diff",
        "proof_level": "directly_observed_from_two_saved_project_files",
        "timestamp_ms": int(time.time() * 1000),
        "before_file": {
            "path": before.project_path,
            "sha256": before.file_hash,
            "size_bytes": before.file_size_bytes,
        },
        "after_file": {
            "path": after.project_path,
            "sha256": after.file_hash,
            "size_bytes": after.file_size_bytes,
        },
        "summary": {
            "tracks_added": sorted(after_tracks - before_tracks),
            "tracks_removed": sorted(before_tracks - after_tracks),
            "clips_added": clips_added,
            "clips_removed": clips_removed,
            "clip_count_delta": after.clip_count - before.clip_count,
            "clip_slot_count_delta": after.clip_slot_count - before.clip_slot_count,
            "audio_references_added": sorted(after_audio - before_audio),
            "audio_references_removed": sorted(before_audio - after_audio),
            "file_references_added": sorted(after_files - before_files),
            "file_references_removed": sorted(before_files - after_files),
            "midi_notes_delta": after.midi_note_count - before.midi_note_count,
            "automation_points_delta": (
                after.automation_point_count - before.automation_point_count
            ),
            "bpm_changed": after.transport_bpm != before.transport_bpm,
            "loop_changed": (
                after.transport_loop_on != before.transport_loop_on
                or after.transport_loop_range != before.transport_loop_range
            ),
            "locators_delta": after.locator_count - before.locator_count,
        },
        "limitations": LIMITATIONS,
    }


def _extract_track(index: int, track_el: ET.Element) -> TrackInfo:
    clips, clip_slot_count = _extract_clips(track_el)
    file_references = _unique_file_references(_extract_file_references(track_el))
    midi_notes = _count_midi_notes(track_el)
    automation_points = sum(1 for _ in track_el.iter("AutomationPoint"))

    return TrackInfo(
        index=index,
        track_id=track_el.get("Id", ""),
        name=_track_name(track_el),
        track_type=track_el.tag,
        devices=tuple(_extract_devices(track_el)),
        file_references=file_references,
        clips=tuple(clips),
        clip_slot_count=clip_slot_count,
        automation_point_count=automation_points,
        midi_note_count=midi_notes,
        group_id=_value(track_el.find("TrackGroupId")),
        routing_input=_value(track_el.find(".//AudioInputRouting/Target")),
        routing_output=_value(track_el.find(".//AudioOutputRouting/Target")),
        sends=tuple(_extract_sends(track_el)),
        is_frozen=_bool_value(track_el.find("Freeze"), False),
        color_index=_int_value(track_el.find("ColorIndex"), -1),
    )


def _extract_clips(track_el: ET.Element) -> tuple[list[ClipInfo], int]:
    clips: list[ClipInfo] = []
    clip_slot_count = sum(1 for _ in track_el.iter("ClipSlot"))

    for clip_el in track_el.iter():
        if clip_el.tag not in {"AudioClip", "MidiClip"}:
            continue

        start = _float_value(clip_el.find("CurrentStart"), 0.0)
        end = _float_value(clip_el.find("CurrentEnd"), start)
        file_ref_el = clip_el.find(".//FileRef/Path")
        clips.append(
            ClipInfo(
                name=_value(clip_el.find("Name")),
                clip_type=clip_el.tag,
                position_beats=start,
                length_beats=max(0.0, end - start),
                file_reference=_value(file_ref_el),
                warp_on=clip_el.find(".//WarpMode") is not None,
            )
        )

    return clips, clip_slot_count


def _extract_devices(track_el: ET.Element) -> Iterable[DeviceInfo]:
    for device_chain in track_el.iter("DeviceChain"):
        devices_el = device_chain.find(".//Devices")
        if devices_el is None:
            continue
        for device_el in devices_el:
            user_name = _value(device_el.find(".//UserName"))
            preset_name = _value(device_el.find(".//SelectedPresetName"))
            yield DeviceInfo(
                name=user_name or preset_name or device_el.tag,
                device_type=device_el.tag,
                preset_name=preset_name,
            )


def _extract_file_references(track_el: ET.Element) -> Iterable[FileReference]:
    for file_ref in track_el.iter("FileRef"):
        relative = _value(file_ref.find("RelativePath"))
        absolute = _value(file_ref.find("Path"))
        if relative:
            yield FileReference(
                path=relative,
                reference_type="relative",
                category=_reference_category(relative),
            )
        if absolute:
            yield FileReference(
                path=absolute,
                reference_type="absolute",
                category=_reference_category(absolute),
            )


def _extract_sends(track_el: ET.Element) -> Iterable[SendInfo]:
    for send_holder in track_el.iter("TrackSendHolder"):
        target = _value(send_holder.find(".//Send/Target"))
        if not target:
            continue
        yield SendInfo(
            target=target,
            level=_float_value(send_holder.find(".//Send/Manual"), 0.0),
        )


def _count_midi_notes(track_el: ET.Element) -> int:
    count = 0
    for notes_el in track_el.iter("Notes"):
        for key_track in notes_el.iter("KeyTrack"):
            count += sum(1 for _ in key_track.iter("MidiNoteEvent"))
    return count


def _track_name(track_el: ET.Element) -> str:
    name_el = track_el.find("Name")
    if name_el is None:
        return ""
    return (
        _value(name_el.find("EffectiveName"))
        or _value(name_el.find("UserName"))
        or _value(name_el)
    )


def _transport_bpm(live_set: ET.Element) -> float:
    return _float_value(live_set.find("Transport/.//Tempo/Manual"), 120.0)


def _time_signature(live_set: ET.Element) -> tuple[int, int]:
    time_sig_el = live_set.find(".//TimeSignature")
    if time_sig_el is None:
        return (4, 4)
    return (
        _int_value(time_sig_el.find(".//Numerator"), 4),
        _int_value(time_sig_el.find(".//Denominator"), 4),
    )


def _loop_range(live_set: ET.Element) -> tuple[float, float]:
    transport = live_set.find("Transport")
    if transport is None:
        return (0.0, 0.0)
    return (
        _float_value(transport.find("LoopStart"), 0.0),
        _float_value(transport.find("LoopLength"), 0.0),
    )


def _reference_category(path: str) -> str:
    suffix = Path(path).suffix.lower()
    if suffix in AUDIO_EXTENSIONS:
        return "audio"
    if suffix in ABLETON_PRESET_EXTENSIONS:
        return "ableton_preset"
    return "other"


def _unique_file_references(refs: Iterable[FileReference]) -> tuple[FileReference, ...]:
    seen: set[tuple[str, str, str]] = set()
    unique: list[FileReference] = []
    for ref in refs:
        key = (ref.path, ref.reference_type, ref.category)
        if ref.path and key not in seen:
            seen.add(key)
            unique.append(ref)
    return tuple(unique)


def _value(element: ET.Element | None, default: str = "") -> str:
    if element is None:
        return default
    return element.get("Value", default)


def _float_value(element: ET.Element | None, default: float) -> float:
    try:
        return float(_value(element, str(default)))
    except ValueError:
        return default


def _int_value(element: ET.Element | None, default: int) -> int:
    try:
        return int(_value(element, str(default)))
    except ValueError:
        return default


def _bool_value(element: ET.Element | None, default: bool) -> bool:
    raw = _value(element, str(default).lower()).lower()
    return raw in {"true", "1", "yes"}


def _stable_hash(value: dict[str, Any]) -> str:
    # Avoid importing json into hot parsing paths; repr is stable for our fixed key order.
    return hashlib.sha256(repr(value).encode("utf-8")).hexdigest()[:16]
