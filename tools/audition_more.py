import asyncio, pathlib, edge_tts
VOICES = """en-US-AndrewNeural en-US-BrianNeural en-US-ChristopherNeural en-US-EricNeural en-US-RogerNeural
en-US-SteffanNeural en-US-JennyNeural en-US-EmmaNeural en-US-MichelleNeural en-US-AvaNeural en-US-AnaNeural
en-GB-ThomasNeural en-GB-LibbyNeural en-GB-MaisieNeural en-AU-NatashaNeural en-CA-LiamNeural en-CA-ClaraNeural
en-IE-ConnorNeural en-IE-EmilyNeural en-NZ-MitchellNeural en-NZ-MollyNeural en-ZA-LukeNeural en-ZA-LeahNeural
en-HK-SamNeural en-HK-YanNeural en-US-AndrewMultilingualNeural en-US-BrianMultilingualNeural
en-AU-WilliamMultilingualNeural en-IN-PrabhatNeural en-IN-NeerjaNeural""".split()
LINE = "I'm starving! Please help me, the queue is out the door."
out = pathlib.Path("assets/vo/_audition2"); out.mkdir(parents=True, exist_ok=True)
async def one(v):
    try: await edge_tts.Communicate(LINE, v).save(str(out / f"{v}.mp3"))
    except Exception as e: print("skip", v, e)
async def main():
    sem = asyncio.Semaphore(4)
    async def go(v):
        async with sem: await one(v)
    await asyncio.gather(*(go(v) for v in VOICES))
asyncio.run(main())