from pathlib import Path
exec(Path(__file__).with_name('evidence6570.py').read_text('utf8').split('def read(')[0])
sheet('daylight/light','6570 Del Playa     /     What lights the porch?','Identical camera and exposure in each pair. Top and middle rows isolate sun and sky. The last pair shows the effect of cloud cover.',[
 ('Sun only   /   123,000 lux','daylight/Sun.png'),('Sky only   /   17,000 environment strength','daylight/Sky.png'),
 ('Sun and 30% sky fill','daylight/Reduced.png'),('Sun and full sky fill   /   Scene default','daylight/Porch.png'),
 ('Clear','daylight/Clear.png'),('77% cloud cover   /   Mean sun attenuation','daylight/Cloudy.png')],2,720,405)
sheet('daylight/revision','6570 Del Playa     /     Glass, surfaces and ground cover','Engine captures from matching cameras. Source sizes differ. The new material pass also changes exterior texture response.',[(label+'   /   '+title,prefix+'/'+file+'.png')for file,title in [('Sash','Window'),('Drip','Sill'),('Grass','Lawn')]for label,prefix in [('Previous','fabric/installed'),('Updated','daylight')]],2,720,405)
sheet('fabric/studio','Studio     /     Scene switching','Presented views captured by the updated Studio build. Each scene has its own materials and lighting.',[('Isla Vista    /    6570','studio-6570.png'),('Sponza    /    Return','studio-sponza-return.png')],2,736,552)
