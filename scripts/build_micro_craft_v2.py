"""Build with python -B scripts/build_micro_craft_v2.py. CPU only."""
import argparse
from micro_v2 import garden, street, campus
from micro_v2.shop import begin, export

KIT=[
 ('sb_bird_of_paradise',garden.paradise),
 ('sb_agave_succulent_cluster',garden.agave),
 ('sb_lavender_rosemary_bush',garden.lavender),
 ('sb_cattails_wetland_reeds',garden.cattails),
 ('sb_beach_kelp_driftwood',garden.wrack),
 ('sb_eucalyptus_leaf_litter',garden.litter),
 ('iv_downspout_splashblock',street.downspout),
 ('iv_mailbox_cluster_dp',street.mailbox),
 ('iv_porch_terracotta_pots',street.pots),
 ('iv_surfboard_rack_delplaya',street.rack),
 ('iv_beach_shower_fixture',street.shower),
 ('iv_wood_gate_latch_bolts',street.gate),
 ('iv_rooftop_hvac_unit',campus.hvac),
 ('iv_rooftop_solar_array',campus.solar),
 ('iv_park_trash_recycling',campus.waste),
 ('iv_cafe_umbrella_table',campus.cafe),
]

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--only',nargs='+',type=int,help='Rebuild selected 1-based asset numbers')
    parser.add_argument('--verify-only',action='store_true')
    parser.add_argument('--build-only',action='store_true')
    args=parser.parse_args()
    if not args.verify_only:
        for i,(name,fn) in enumerate(KIT):
            if not args.only or i+1 in args.only:
                begin(i)
                fn()
                export(name,i in [6,11])
    if not args.build_only:
        from micro_v2.proof import verify
        verify([name for name,_ in KIT])

