"""Package only the four finished bundles/manifests and five public templates."""
import argparse
from pathlib import Path
from zipfile import ZipFile


def package(bundles, destination):
    templates=Path(__file__).parent/'templates'
    files=[templates/name for name in ('ModInfo.json','TICouncilorAppearanceTemplate.json',
           'TIFactionTemplate.json','TIGlobalConfig.json','TIOfficerTemplate.json')]
    files.extend(bundles/(base+ext) for base in ('touhou_ti','touhou_ti_video') for ext in ('','.manifest'))
    for file in files:
        if not file.is_file():
            raise FileNotFoundError(file)
    with ZipFile(destination,'x') as z:
        for file in files:
            z.write(file,'GensokyoOrbit/'+file.name)
    with ZipFile(destination) as z:
        if z.testzip() or len(z.namelist())!=9:
            raise ValueError('归档校验失败')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('bundles',type=Path)
    p.add_argument('destination',type=Path)
    args=p.parse_args()
    package(args.bundles,args.destination)
