"""Write the H3 inputs and the episode's approved Drama 3 voice settings."""

import hashlib
import pprint
import tarfile
import tomllib
from pathlib import Path


PROJECT = Path(__file__).resolve().parent
REPO = PROJECT.parents[2]
PILOT = REPO / "projects/test/onee-audiolock-validation"
OUT = REPO / "output" / PROJECT.relative_to(REPO / "projects") / "work" / "inputs"
VOICE_ROOT = REPO.parent / "Voice"
REFERENCES = ("quiconda_source.png", "quiconda_chest.png", "quiconda_left_3q.png")
DETAIL_SHOTS = {"09a_neck", "09b_shoulders", "09c_heels"}
CONTINUING_SPEECH = {"12a_reassure", "12b_ally", "13b_sendoff"}


def format_prompt(description, soundscape):
    return (
        f"integrated_multimodal_description: [Shot 1] {description}\n\n"
        f"overall_soundscape: {soundscape}\n"
        "non_diegetic_music: N/A\n"
    )


def write_prompts(shots, fixed_layer):
    prompts = OUT / "prompts"
    prompts.mkdir(exist_ok=True)
    for shot in shots:
        if "h3_scene" not in shot:
            continue
        line = shot.get("narration")
        dialogue = ""
        soundscape = "Quiet natural room tone from a small bar at night."
        if shot["h3_audio_lock"]:
            dialogue = f" Quiconda speaks <d>[Japanese] {line}</d> with clear natural mouth movement."
            soundscape += " Close Japanese dialogue follows the supplied voice recording."
        elif "walk" in shot["id"] or "heels" in shot["id"]:
            soundscape += " Natural heel steps on the dark wooden aisle."
        elif "sit" in shot["id"]:
            soundscape += " A quiet stool creak and natural movement of fabric."
        elif shot["id"] == "09b_shoulders":
            soundscape += " One soft exhale and the settling of velvet."
        description = f"{fixed_layer} {shot['h3_scene']}{dialogue}"
        if "walk" in shot["id"]:
            middle = (round(shot["duration"] * 24) - 1) // 2 / 24
            end = (round(shot["duration"] * 24) - 1) / 24
            description = (
                f"{shot['h3_scene']} The pictures show consecutive moments of a single "
                "fixed-camera take of the same elegant Japanese drag host. Keep the wide "
                "head-to-hem composition, doorframe, floor, curtain and stool fixed as the person "
                "moves through the aisle at a continuous natural pace. Quiconda keeps the long "
                "black waves, plum winged makeup, gold star, left gold crescent, burgundy velvet gown "
                "and black gloves throughout. "
                f"<Picture 1> is the doorway at 0.00 seconds, <Picture 2> is mid-aisle at {middle:.4f} "
                f"seconds, and <Picture 3> is beside the stool at {end:.4f} seconds. The same camera "
                "sees her approach smoothly in one continuous shot."
            )
        elif shot["id"] in {"05_verdict", "08b_verdict"}:
            end = (round(shot["duration"] * 24) - 1) / 24
            description = (
                "One continuous 50mm locked medium close-up of the elegant Japanese drag bar mama "
                "Quiconda sitting on the same low stool. Her gloved hands rest folded in her lap "
                "throughout. Keep the dark paneling, warm doorway and slim edge of the bar at "
                "frame right fixed exactly where the reference shows them. Maintain the face, dark "
                "waves, plum makeup, gold star, left gold crescent and burgundy velvet from the "
                "reference. "
                f"<Picture 1> shows the seated pose at 0.00 seconds and <Picture 2> shows that "
                f"same framing at {end:.4f} seconds. {shot['h3_scene']}{dialogue} "
                "After the line, her lips close into a small knowing smile."
            )
        elif shot["id"] in DETAIL_SHOTS:
            end = (round(shot["duration"] * 24) - 1) / 24
            description = (
                f"{shot['h3_scene']} <Picture 1> shows the precise first framing at 0.00 seconds. "
                f"<Picture 2> shows the last framing at {end:.4f} seconds. "
                "Interpolate these moments as one continuous take in the same warm, dark wooden bar. "
                "Quiconda retains her gold crescent, dark waves and burgundy velvet as visible in "
                "the two photographs. She performs the motion quietly with relaxed closed lips."
            )
        elif shot["id"] == "11_turn" or shot["id"] in CONTINUING_SPEECH:
            end = (round(shot["duration"] * 24) - 1) / 24
            description = (
                f"{shot['h3_scene']} <Picture 1> is the exact framing at 0.00 seconds and "
                f"<Picture 2> anchors the matching framing at {end:.4f} seconds. "
                "Keep Quiconda's face, gaze, gold crescent, black waves and velvet gown as shown. "
                "The background lights and visible objects remain in their places. "
                f"Keep the focus on her expression and speech in a single continuous take.{dialogue}"
            )
        prompt = format_prompt(description, soundscape)
        (prompts / f"{shot['id']}.txt").write_text(prompt, encoding="utf-8")


def write_voice_settings(shots, voice_config):
    character = voice_config["character"]
    profile_path = VOICE_ROOT / "characters" / character / "voice.toml"
    project_voice = VOICE_ROOT / "projects" / PROJECT.relative_to(REPO / "projects") / "voice.toml"
    if not VOICE_ROOT.is_dir():
        profile_path = REPO / "voices" / character / "voice.toml"
    with profile_path.open("rb") as source:
        profile = tomllib.load(source)
    approved = profile["approved_cta"]
    take_path = profile_path.parent / approved["wav"]
    if project_voice.is_file():
        with project_voice.open("rb") as source:
            part = tomllib.load(source)["approved"]["13a_cta"]
        take_path = project_voice.parent / part["wav"]
        if part["sha256"] != approved["sha256"]:
            raise ValueError("The project dialogue does not match the approved Quiconda take")
    reference = profile_path.parent / profile["reference_wav"]
    for path, checksum in ((reference, profile["reference_sha256"]), (take_path, approved["sha256"])):
        if hashlib.sha256(path.read_bytes()).hexdigest() != checksum:
            raise ValueError(f"The approved voice asset differs: {path}")
    directions = voice_config.get("directions", {})
    lines = []
    for shot in shots:
        if not shot.get("narration"):
            continue
        direction = directions.get(shot["id"], "")
        if shot["narration"] == approved["text"]:
            direction = approved["direction"]
        delay = shot.get("narration_delay", 0.0)
        lines.append({
            "id": shot["id"], "text": shot["narration"], "direction": direction,
            "max_seconds": round(shot["duration"] - delay, 3),
        })
    contents = (
        "# voice_drama3.ipynb の設定セルに反映する値\n"
        'PROJECT_PATH = "short/onee-posture-01"\n'
        f'VOICE_PROFILE = "/content/onee_episode/quiconda/{profile_path.name}"\n'
        "REDESIGN = False\n"
        f"LINES = {pprint.pformat(lines, width=100, sort_dicts=False)}\n\n"
    )
    (OUT / "drama3_settings.py").write_text(contents, encoding="utf-8")
    return ((profile_path, profile_path.name), (reference, reference.name), (take_path, approved["wav"]))


def main():
    project = tomllib.loads((PROJECT / "project.toml").read_text(encoding="utf-8"))
    brief = (PROJECT / "brief.md").read_text(encoding="utf-8")
    character = brief.split("**人物**")[1].split("**空間と光**")[0].strip()
    setting = brief.split("**空間と光**")[1].strip().split("\n\n", 1)[0]
    fixed_layer = f"{character} {setting}"
    OUT.mkdir(parents=True, exist_ok=True)
    write_prompts(project["shots"], fixed_layer)
    voice_assets = write_voice_settings(project["shots"], project["voice"])
    pilot_prompt = OUT / "onee-pilot.txt"
    pilot_prompt.write_text(format_prompt(
        f"{fixed_layer} Eye-level 50mm chest-up portrait at the counter with a gentle push-in. "
        "She looks into the lens and says <d>[Japanese] やだ、何それ。そういうとこ好きよ。</d> "
        "A quick playful eyebrow lift gives way to a small breathy chuckle and a natural blink "
        "before she settles into a warm, quiet smile. Keep both eyes and lips clearly in view. "
        "Her mouth movement follows the supplied voice and chuckle.",
        "The supplied close Japanese voice with a soft chuckle and gentle bar room tone.",
    ), encoding="utf-8")
    with tarfile.open(OUT / "onee_audiolock_bundle.tar.gz", "w:gz") as bundle:
        for path in (
            PILOT / "audio/onee-final.wav", pilot_prompt,
            *(PROJECT / "refs" / name for name in REFERENCES),
        ):
            bundle.add(path, arcname=path.name)
    with tarfile.open(OUT / "onee_episode_inputs.tar.gz", "w:gz") as bundle:
        bundle.add(PROJECT / "project.toml", arcname="project.toml")
        bundle.add(OUT / "drama3_settings.py", arcname="drama3_settings.py")
        for path, name in voice_assets:
            bundle.add(path, arcname=f"quiconda/{name}")
        scripts = REPO / "colab" / "cli_scripts"
        bundle.add(scripts / "run_onee_audiolock_validation.py", arcname="run_onee_audiolock_validation.py")
        bundle.add(scripts / "run_onee_episode.py", arcname="run_onee_episode.py")
        crop = PROJECT / "refs" / "quiconda_source_bust.png"
        if crop.is_file():
            bundle.add(crop, arcname=crop.name)
        for shot in project["shots"]:
            if "h3_scene" in shot:
                name = f'{shot["id"]}.txt'
                bundle.add(OUT / "prompts" / name, arcname=f"prompts/{name}")
        for guide in sorted((PROJECT / "refs" / "guides").glob("*.png")):
            bundle.add(guide, arcname=f"guides/{guide.name}")


if __name__ == "__main__":
    main()
