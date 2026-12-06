"""What sits behind each door of the calendar.

Each entry is (title, icon, body). Door 24 holds the flag, filled in from the
FLAG variable. Every secret must stay under n, so sealing fails at startup if
a door is too long.
"""

DOORS = [
    (
        "Welcome to the Workshop",
        "🎅",
        "Ho ho ho! The North Pole workshop is open for the season. "
        "One door a day, no more, no less. Patience is a virtue, "
        "and so is not getting coal in your stocking.",
    ),
    (
        "Gingerbread Gang",
        "🍪",
        "Mrs Claus's gingerbread: 350 g flour, 2 tsp ginger, 125 g butter, "
        "100 g brown sugar, 1 egg, 4 tbsp golden syrup. 180°C, 10 minutes. "
        "Eat the evidence.",
    ),
    (
        "Time Capsule",
        "⏳",
        "In 1999 Ron Rivest sealed a puzzle at MIT meant to take 35 years of "
        "squaring. In 2019 a Belgian solved it at home. The note inside read "
        '"!!! Happy Birthday LCS !!!"',
    ),
    (
        "Reindeer Roll Call",
        "🦌",
        "Dasher, Dancer, Prancer, Vixen, Comet, Cupid, Donner, Blitzen, "
        "and of course Rudolph. Nine reindeer, one sleigh, zero parking tickets.",
    ),
    (
        "Snow Day",
        "⛄",
        "No two snowflakes are alike, but every snowman has the same carrot nose. "
        "Go build one. Scarves are mandatory.",
    ),
    (
        "St Nicholas Day",
        "👢",
        "Leave your boots by the door tonight. Good children find chocolate coins "
        "inside. Everyone else finds a very polite note.",
    ),
    (
        "Cocoa Hour",
        "☕",
        "Hot chocolate rule of thumb: one marshmallow per year of good behaviour. "
        "Elves are permitted unlimited marshmallows for tax reasons.",
    ),
    (
        "Tinsel Town",
        "✨",
        "Tinsel was first made in 1610 from real silver. These days it's plastic, "
        "and it still ends up in the cat.",
    ),
    (
        "Carol Practice",
        "🎶",
        "The elf choir is rehearsing. Tenors at the back, sopranos at the front, "
        "and whoever keeps playing the kazoo, please stop.",
    ),
    (
        "Ornament Inspection",
        "🔴",
        "Every bauble is checked for shine, roundness and structural integrity. "
        "Three were rejected this year for being 'too cube-shaped'.",
    ),
    (
        "Sleigh Maintenance",
        "🛷",
        "Runners waxed, bells tuned, cup holders installed. The sleigh now does "
        "0 to 100 in 3 seconds, assuming tailwind and reindeer cooperation.",
    ),
    (
        "Mistletoe Warning",
        "🌿",
        "Health and safety reminder: mistletoe has been hung in the canteen doorway. "
        "Plan your lunch route accordingly.",
    ),
    (
        "Santa Lucia",
        "🕯️",
        "Today the elves wear crowns of candles and hand out saffron buns. "
        "The fire extinguishers have been placed nearby, just in case.",
    ),
    (
        "Wrapping Paper Olympics",
        "🎁",
        "Today's event: wrap a bicycle without it looking like a bicycle. "
        "Current record holder: Bernard, with a convincing 'large potato'.",
    ),
    (
        "Naughty or Nice",
        "📋",
        "The list has been checked once. The audit team is checking it twice. "
        "Appeals may be submitted in writing before 24 December.",
    ),
    (
        "Pudding Stir-Up",
        "🍮",
        "Everyone in the household gives the Christmas pudding a stir and makes a wish. "
        "Stir east to west, in honour of the Three Wise Men.",
    ),
    (
        "Frosty Facts",
        "❄️",
        "A typical snowflake falls at about 1.5 km/h, which means the one you are "
        "looking at may have been travelling for an hour. Respect it.",
    ),
    (
        "Elf Talent Show",
        "🎭",
        "Winners: juggling candy canes (gold), interpretive dance as a pine tree (silver), "
        "and reciting pi to 50 places while wrapping presents (bronze).",
    ),
    (
        "Christmas Jumper Day",
        "🧶",
        "The uglier, the better. Bonus points for flashing lights, "
        "3D pom-poms, or a sweater that plays music when pressed.",
    ),
    (
        "Winter Solstice Eve",
        "🌙",
        "Tomorrow is the shortest day of the year. More time for stargazing, "
        "and a perfect excuse to stay in bed.",
    ),
    (
        "Longest Night",
        "🌌",
        "The solstice is here. From tomorrow, the days get longer again, "
        "and so does the queue at the toy shop.",
    ),
    (
        "Final Toy Count",
        "🧸",
        "Teddy bears: 1,204,331. Toy trains: 880,002. Rubber ducks: unknown. "
        "They keep escaping into the bathtub department.",
    ),
    (
        "Christmas Eve Eve",
        "🎄",
        "The reindeer are fed, the route is planned and the cookies are "
        "being pre-tasted for quality. One more sleep until the big night.",
    ),
    (
        "Christmas Eve",
        "🌟",
        "You made it to the last door! Merry Christmas from everyone at the workshop. "
        "Here is your present: {flag}",
    ),
]
