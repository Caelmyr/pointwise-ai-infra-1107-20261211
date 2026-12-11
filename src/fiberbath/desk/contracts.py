"""Operations common to terminal and HTTP transports."""

SHELF_READ = frozenset({'grid','uses','card','inventory','custody','deliveries.csv','materials','source-audit','journal-size','coupons'})
ITEM_READ = frozenset({'marginals','cycles','cycle-sheet','loop','loop-gap','loop-report',
                       'shift','envelope','trace','trace-span','ticket',
                       'label.txt','checklist','instrument','gaps','mark','extrema','time-by-mark','certificate-card','permit-use','envelope-compare','floor-status','receipt-range','board','shift-board','supplements','cache'})
SHELF_POST = frozenset({'sweep','certificate','install','open','open-shift','range','manifest','history','delivery-page','installations','requester','check-grid','office-status','journal-entry','journal-generation','destination-load','journal-link'})
ITEM_POST = frozenset({'compare','branch','targets','record','motion','photos','dispatch','verify','round','sample-clock','mark-photos','survey','witness-check','gauge-match','supplement','backfill','cache-frames'})
WRITES = frozenset({'sweep','certificate','install','open','open-shift','record','supplement','backfill','cache-frames','dispatch','verify'})


def operations():
    return [('GET',name,False) for name in sorted(SHELF_READ)]+[('GET',name,True) for name in sorted(ITEM_READ)]+[
        ('POST',name,False) for name in sorted(SHELF_POST)]+[('POST',name,True) for name in sorted(ITEM_POST)]
