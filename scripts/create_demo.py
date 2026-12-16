"""Generate original Storyboarder-compatible demo art; no upstream assets."""
import json
from pathlib import Path
import struct
import zlib
import wave
import math

def png_bytes(width=320, height=180, scene=0):
    rows=[]
    people=[[(90,115),(210,115)],[(115,115),(190,115)],[(170,115)]][scene%3]
    for y in range(height):
        row=bytearray()
        for x in range(width):
            color=(int(120+y*.25),int(185+y*.1),230,255) if y<126 else (63,85,79,255)
            if y>140 and abs(x-width//2) < (y-135)*2:
                color=(180,162,127,255)
            if (x-(255-scene*30))**2+(y-38)**2<19**2:
                color=(255,211,112,255)
            for px,py in people:
                if (x-px)**2+(y-(py-25))**2<7**2 or (abs(x-px)<4 and py-18<=y<=py+7) or (py+5<y<py+25 and min(abs(x-px-(y-py-5)*.5),abs(x-px+(y-py-5)*.5))<3):
                    color=(28,36,47,255)
            row.extend(color)
        rows.append(b"\x00"+bytes(row))
    def chunk(kind,data):
        return struct.pack(">I",len(data))+kind+data+struct.pack(">I",zlib.crc32(kind+data)&0xffffffff)
    return b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",width,height,8,6,0,0,0))+chunk(b"IDAT",zlib.compress(b"".join(rows)))+chunk(b"IEND",b"")

def create_demo(folder):
    folder=Path(folder);images=folder/"images";images.mkdir(parents=True,exist_ok=True)
    boards=[]
    for i,(name,note) in enumerate([("Arrival","Establish the space. A traveler enters."),("Encounter","The travelers meet; hold for the exchange."),("Departure","One traveler leaves toward the light.")]):
        code=f"D{i:04d}";namefile=f"board-{i+1}-{code}.png"
        (images/namefile).write_bytes(png_bytes(scene=i))
        boards.append({"uid":code,"url":namefile,"shot":name,"duration":1500+i*500,"notes":note,"dialogue":"We meet again." if i==1 else "","layers":{"reference":{"url":namefile,"opacity":1}}})
    with wave.open(str(images/"demo.wav"),"wb") as sound:
        sound.setnchannels(1);sound.setsampwidth(2);sound.setframerate(22050)
        sound.writeframes(b"".join(struct.pack("<h",int(math.sin(i/22050*math.pi*440)*900)) for i in range(11025)))
    boards[0]["audio"]={"filename":"demo.wav","duration":500}
    data={"version":"3.0.0","aspectRatio":16/9,"fps":24,"defaultBoardTiming":2000,"boards":boards}
    path=folder/"demo.storyboarder";path.write_text(json.dumps(data,indent=2),encoding="utf-8")
    return path

if __name__=="__main__":
    import sys
    print(create_demo(sys.argv[1] if len(sys.argv)>1 else "demo"))

