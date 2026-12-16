"""Preview act results: deterministic, single-payment bonus tally."""

def time_bonus(ticks):
    if ticks<0:raise ValueError('Negative elapsed time')
    # Classic-style preview brackets; exact Origins rules not verified.
    for seconds,points in ((30,50000),(60,10000),(90,5000),(120,4000),(180,3000),(240,2000),(300,1000),(600,100)):
        if ticks<seconds*60:return points
    return 0


class Results:
    DELAY=90
    RATE=100
    def __init__(self,game,elapsed):
        self.game=game
        self.ring_bonus=max(0,game.rings)*100
        self.time_bonus=time_bonus(elapsed)
        self.total=self.ring_bonus+self.time_bonus
        self.remaining=self.total
        self.paid=0;self.age=0;self.wait=0

    @property
    def complete(self):
        return self.remaining==0 and self.wait>=self.DELAY

    def tick(self,skip=False):
        if self.complete:return
        self.age+=1
        if self.remaining:
            n=self.remaining if skip else min(self.RATE,self.remaining)
            self.remaining-=n;self.paid+=n;self.game.score+=n
        else:self.wait+=1

    def draw(self,image):
        from PIL import ImageDraw
        d=ImageDraw.Draw(image)
        d.rectangle((75,45,image.width-75,190),fill='#142233',outline='white')
        rows=[('ACT 2 CLEAR',''),('TIME BONUS',self.time_bonus),('RING BONUS',self.ring_bonus),
              ('REMAINING',self.remaining),('SCORE',self.game.score)]
        for i,(label,value) in enumerate(rows):
            y=58+i*24
            d.text((88,y),label,fill='white')
            d.text((image.width-88,y),str(value),fill='white',anchor='ra')
        return image
