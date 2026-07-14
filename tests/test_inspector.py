from __future__ import annotations

import gzip
import json
import tempfile
import unittest
from pathlib import Path

from als_project_inspector import diff_projects, extract_compact_project, extract_project


def _write_als(xml: str, path: Path) -> None:
    with gzip.open(path, "wb") as handle:
        handle.write(xml.encode("utf-8"))


def _project_xml(extra_track: str = "") -> str:
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<Ableton>
  <LiveSet>
    <Tracks>
      <AudioTrack Id="1">
        <Name><EffectiveName Value="Drums"/></Name>
        <ColorIndex Value="4"/>
        <DeviceChain>
          <MainSequencer>
            <ClipSlotList>
              <ClipSlot>
                <AudioClip>
                  <Name Value="Kick Clip"/>
                  <CurrentStart Value="0"/>
                  <CurrentEnd Value="4"/>
                  <WarpMode Value="Beats"/>
                  <Sample>
                    <FileRef>
                      <RelativePath Value="Samples/Kick.wav"/>
                      <Path Value="/tmp/Kick.wav"/>
                    </FileRef>
                  </Sample>
                </AudioClip>
              </ClipSlot>
              <ClipSlot/>
            </ClipSlotList>
          </MainSequencer>
          <AudioToAudioDeviceChain>
            <Devices>
              <Eq8><UserName Value="Track EQ"/></Eq8>
            </Devices>
          </AudioToAudioDeviceChain>
        </DeviceChain>
      </AudioTrack>
      <MidiTrack Id="2">
        <Name><EffectiveName Value="Bass"/></Name>
        <DeviceChain>
          <MainSequencer>
            <ClipSlotList>
              <ClipSlot>
                <MidiClip>
                  <Name Value="Bass MIDI"/>
                  <CurrentStart Value="0"/>
                  <CurrentEnd Value="8"/>
                  <Notes>
                    <KeyTrack>
                      <MidiNoteEvent/>
                      <MidiNoteEvent/>
                    </KeyTrack>
                  </Notes>
                </MidiClip>
              </ClipSlot>
            </ClipSlotList>
          </MainSequencer>
          <InstrumentDevice>
            <FileRef>
              <RelativePath Value="Devices/Bass.adv"/>
              <Path Value="/tmp/Bass.adv"/>
            </FileRef>
          </InstrumentDevice>
        </DeviceChain>
      </MidiTrack>
      {extra_track}
    </Tracks>
    <Transport>
      <Tempo><Manual Value="128"/></Tempo>
      <LoopOn Value="true"/>
      <LoopStart Value="1"/>
      <LoopLength Value="16"/>
    </Transport>
    <TimeSignature>
      <Numerator Value="3"/>
      <Denominator Value="4"/>
    </TimeSignature>
    <Locators><Locator/></Locators>
  </LiveSet>
</Ableton>
"""


class InspectorTests(unittest.TestCase):
    def test_extract_project_emits_snapshot_json(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            als_path = Path(tmp) / "project.als"
            _write_als(_project_xml(), als_path)

            report = extract_project(als_path)

        self.assertEqual(report["claim_type"], "saved_ableton_project_snapshot")
        self.assertEqual(report["summary"]["track_count"], 2)
        self.assertEqual(report["summary"]["clip_count"], 2)
        self.assertEqual(report["summary"]["clip_slot_count"], 3)
        self.assertEqual(report["summary"]["audio_reference_count"], 2)
        self.assertEqual(report["summary"]["file_reference_count"], 4)
        self.assertEqual(report["summary"]["midi_note_count"], 2)
        self.assertEqual(report["summary"]["bpm"], 128.0)
        self.assertEqual(report["summary"]["time_signature"], {"numerator": 3, "denominator": 4})
        self.assertEqual(report["tracks"][0]["name"], "Drums")
        self.assertEqual(report["tracks"][0]["devices"][0]["name"], "Track EQ")
        self.assertEqual(report["tracks"][1]["file_references"][0]["category"], "ableton_preset")

        json.dumps(report)

    def test_diff_projects_emits_json_diff(self) -> None:
        extra_track = """
      <AudioTrack Id="3">
        <Name><EffectiveName Value="Vocal"/></Name>
        <DeviceChain><MainSequencer><ClipSlotList/></MainSequencer></DeviceChain>
      </AudioTrack>
"""
        with tempfile.TemporaryDirectory() as tmp:
            before_path = Path(tmp) / "before.als"
            after_path = Path(tmp) / "after.als"
            _write_als(_project_xml(), before_path)
            _write_als(_project_xml(extra_track=extra_track), after_path)

            report = diff_projects(before_path, after_path)

        self.assertEqual(report["claim_type"], "saved_ableton_project_diff")
        self.assertEqual(report["summary"]["tracks_added"], ["Vocal"])
        self.assertEqual(report["summary"]["tracks_removed"], [])
        json.dumps(report)

    def test_extract_compact_project_keeps_sample_origins(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            als_path = Path(tmp) / "project.als"
            _write_als(_project_xml(), als_path)

            report = extract_compact_project(als_path)

        self.assertEqual(report["claim_type"], "saved_ableton_project_compact_summary")
        self.assertEqual(report["summary"]["track_count"], 2)
        self.assertEqual(report["tracks"][0]["name"], "Drums")
        self.assertEqual(report["tracks"][0]["sample_origins"][0], "Samples/Kick.wav")
        self.assertEqual(report["tracks"][0]["sample_origins"][1], "/tmp/Kick.wav")
        json.dumps(report)


if __name__ == "__main__":
    unittest.main()
