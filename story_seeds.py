"""Story seeds: famous, well-documented business stories, each with the Wikipedia article that proves it.

Why: the AI story scout often invents anecdotes ('a wrong barcode made Crocs', 'a 2005 Google typo created
Gmail'). Each one fails the research check and burns the day's AI quota, and the fallback story is often weak.
These seeds are real stories that viewers know. Each one has its own Wikipedia article, so the research always
finds them. The scout still runs when every fitting seed has been used.

Each seed: (angles, brand, topic, wikipedia title). The angle keys are the first word(s) of learn.ANGLES.
"""

SEEDS = [
    # THE BIG MISTAKE / WENT HILARIOUSLY WRONG
    (("MISTAKE", "WRONG"), "Coca-Cola", "The 'New Coke' Flop That Made America Beg for the Old Formula", "New Coke"),
    (("MISTAKE", "COLLAPSE"), "Blockbuster", "Why Blockbuster Laughed Netflix Out of the Room", "Blockbuster LLC"),
    (("MISTAKE",), "Kodak", "The Kodak Engineer Who Invented the Digital Camera in 1975", "Kodak"),
    (("WRONG", "MISTAKE"), "Hoover", "The Hoover Free Flights Promotion That Cost Millions", "Hoover free flights promotion"),
    (("WRONG", "MISTAKE"), "Pepsi", "The 'Number Fever' Bottle Cap That Started Riots", "Number Fever"),
    (("MISTAKE",), "Ford", "The Ford Edsel: A Car America Refused to Buy", "Edsel"),
    (("WRONG", "MISTAKE"), "Netflix", "The Qwikster Split That Lost Netflix 800,000 Subscribers", "Qwikster"),
    (("WRONG",), "McDonald's", "The Arch Deluxe: McDonald's Burger for Grown-Ups Nobody Wanted", "Arch Deluxe"),
    (("WRONG",), "Pepsi", "Crystal Pepsi: The Clear Cola That Vanished", "Crystal Pepsi"),
    (("MISTAKE",), "Microsoft", "The Zune: Microsoft's iPod Killer That Died", "Zune"),
    (("WRONG", "MISTAKE"), "Amazon", "The Fire Phone That Cost Amazon $170 Million", "Fire Phone"),
    (("WRONG",), "Google", "Google Glass: Why the Future Got Banned from Bars", "Google Glass"),
    (("WRONG", "MISTAKE"), "Juicero", "Juicero: The $400 Juicer You Could Beat With Your Hands", "Juicero"),
    (("MISTAKE", "COLLAPSE", "NUMBERS"), "Quibi", "Quibi: $1.75 Billion Gone in Six Months", "Quibi"),
    (("WRONG",), "Nintendo", "The Virtual Boy: Nintendo's Red Headache", "Virtual Boy"),
    (("MISTAKE",), "Atari", "The E.T. Game Atari Buried in the Desert", "E.T. the Extra-Terrestrial (video game)"),
    (("MISTAKE",), "Apple", "The Apple Newton: The Tablet Too Early for Its Time", "Apple Newton"),
    (("WRONG",), "Segway", "Segway: The Scooter That Was Supposed to Change Cities", "Segway"),
    (("MISTAKE",), "Ford", "The Ford Pinto Memo That Put a Price on Lives", "Ford Pinto"),
    (("WRONG",), "Heinz", "Heinz EZ Squirt: Green Ketchup for Kids", "Heinz"),
    (("MISTAKE",), "Yahoo", "Yahoo Said No to Buying Google for $1 Million", "Yahoo"),
    (("MISTAKE",), "Excite", "The Search Engine That Turned Down Google for $750,000", "Excite"),
    (("WRONG",), "Burger King", "The Satisfries Low-Fat Fries Nobody Ordered", "Burger King"),
    (("MISTAKE",), "Decca Records", "The Record Label That Rejected the Beatles", "Decca Records"),

    # THE COLLAPSE
    (("COLLAPSE",), "Enron", "Enron: The Smartest Guys in the Room Who Hid Billions", "Enron scandal"),
    (("COLLAPSE",), "Theranos", "Theranos: The Blood Test That Never Worked", "Theranos"),
    (("COLLAPSE",), "WeWork", "WeWork: From $47 Billion to Bankruptcy", "WeWork"),
    (("COLLAPSE",), "Nokia", "How Nokia Lost the Phone It Invented", "Nokia"),
    (("COLLAPSE",), "BlackBerry", "BlackBerry: The Keyboard That Lost to a Touchscreen", "BlackBerry Limited"),
    (("COLLAPSE",), "Toys R Us", "How a Buyout Killed Toys R Us", "Toys \"R\" Us"),
    (("COLLAPSE",), "Lehman Brothers", "Lehman Brothers: The Weekend Wall Street Broke", "Bankruptcy of Lehman Brothers"),
    (("COLLAPSE",), "Pets.com", "Pets.com: The Sock Puppet That Burned Through Millions", "Pets.com"),
    (("COLLAPSE",), "Webvan", "Webvan: Grocery Delivery Twenty Years Too Early", "Webvan"),
    (("COLLAPSE",), "MySpace", "How MySpace Lost the Internet to Facebook", "Myspace"),
    (("COLLAPSE",), "Sears", "Sears: The Amazon of 1900 That Missed the Internet", "Sears"),
    (("COLLAPSE",), "Pan Am", "Pan Am: The Airline That Owned the Sky", "Pan Am"),
    (("COLLAPSE",), "Polaroid", "Polaroid: Instant Photos, Slow Decline", "Polaroid Corporation"),
    (("COLLAPSE",), "FTX", "FTX: The Crypto Exchange That Vanished in a Week", "Bankruptcy of FTX"),
    (("COLLAPSE",), "Circuit City", "Circuit City Fired Its Best Salespeople", "Circuit City"),
    (("COLLAPSE",), "Borders", "Borders: The Bookstore That Let Amazon Sell Its Books", "Borders Group"),
    (("COLLAPSE",), "Kmart", "Kmart and the Blue Light Special", "Kmart"),
    (("COLLAPSE",), "RadioShack", "RadioShack: From Every Mall to Bankruptcy", "RadioShack"),
    (("COLLAPSE",), "Wirecard", "Wirecard: The $2 Billion That Never Existed", "Wirecard scandal"),
    (("COLLAPSE",), "Bed Bath & Beyond", "Bed Bath & Beyond and the 20% Coupon", "Bed Bath & Beyond"),

    # THE COMEBACK
    (("COMEBACK",), "Apple", "The 1997 Deal: Microsoft's $150 Million That Saved Apple", "History of Apple Inc."),
    (("COMEBACK",), "LEGO", "How LEGO Almost Went Bankrupt in 2003", "The Lego Group"),
    (("COMEBACK",), "Marvel", "Marvel: From Bankruptcy to the Biggest Films Ever", "Marvel Entertainment"),
    (("COMEBACK",), "Starbucks", "The Day Starbucks Closed 7,100 Stores to Teach Coffee", "Starbucks"),
    (("COMEBACK",), "Domino's", "Domino's Admitted Its Pizza Tasted Like Cardboard", "Domino's"),
    (("COMEBACK",), "Old Spice", "The Man Your Man Could Smell Like", "The Man Your Man Could Smell Like"),
    (("COMEBACK",), "Crocs", "Crocs: The Ugly Shoe That Came Back Twice", "Crocs"),
    (("COMEBACK",), "Johnson & Johnson", "The Tylenol Crisis: The Recall That Saved a Brand", "Chicago Tylenol murders"),
    (("COMEBACK",), "Nintendo", "How the Wii Saved Nintendo After the GameCube", "Wii"),
    (("COMEBACK",), "Ford", "Ford Said No to the Bailout", "Ford Motor Company"),
    (("COMEBACK",), "Harley-Davidson", "The Harley-Davidson Buyback That Saved the Company", "Harley-Davidson"),
    (("COMEBACK",), "Netflix", "Netflix: From Mailing DVDs to Making Movies", "Netflix"),
    (("COMEBACK",), "Samsung", "The Galaxy Note 7 Recall and Samsung's Comeback", "Samsung Galaxy Note 7"),
    (("COMEBACK",), "Airbnb", "Airbnb's Cereal Boxes That Kept the Lights On", "Airbnb"),
    (("COMEBACK",), "Chipotle", "Chipotle After the Food Safety Crisis", "Chipotle Mexican Grill"),
    (("COMEBACK",), "Fiat", "How Fiat Rescued Chrysler", "Chrysler"),
    (("COMEBACK",), "Microsoft", "Microsoft's Comeback Under Satya Nadella", "Microsoft"),
    (("COMEBACK",), "Best Buy", "Best Buy Beat Amazon's Showrooming", "Best Buy"),

    # THE RIVALRY
    (("RIVALRY",), "Pepsi", "The Pepsi Challenge: The Blind Test Coke Lost", "Pepsi Challenge"),
    (("RIVALRY",), "Adidas", "Adidas vs Puma: Two Brothers, One Town, One Feud", "Puma (brand)"),
    (("RIVALRY",), "Nintendo", "The Console War: Sega Does What Nintendon't", "Console war"),
    (("RIVALRY",), "McDonald's", "The Burger Wars: McDonald's vs Burger King", "Burger wars"),
    (("RIVALRY",), "Apple", "Get a Mac: Apple's Ads That Mocked the PC", "Get a Mac"),
    (("RIVALRY",), "Sony", "Betamax vs VHS: The Better Tape Lost", "Videotape format war"),
    (("RIVALRY",), "Uber", "Uber vs Lyft: The Price War That Burned Billions", "Lyft"),
    (("RIVALRY",), "Boeing", "Boeing vs Airbus: The A380 Gamble", "Airbus A380"),
    (("RIVALRY",), "Ferrari", "Ford vs Ferrari: The Insult That Won Le Mans", "Ford GT40"),
    (("RIVALRY",), "Toshiba", "Blu-ray vs HD DVD: The Last Disc War", "High-definition optical disc format war"),
    (("RIVALRY",), "Microsoft", "The Browser War: Netscape vs Internet Explorer", "Browser wars"),
    (("RIVALRY",), "Instagram", "Instagram Stories: The Day Snapchat Got Copied", "Snapchat"),

    # THE GAMBLE
    (("GAMBLE",), "Disney", "Walt Disney Bet Everything on Snow White", "Snow White and the Seven Dwarfs (1937 film)"),
    (("GAMBLE",), "Disney", "Disney Bought Pixar for $7.4 Billion", "Pixar"),
    (("GAMBLE", "NUMBERS"), "Facebook", "Why Facebook Paid $1 Billion for Instagram", "Instagram"),
    (("GAMBLE", "NUMBERS"), "Facebook", "The $19 Billion WhatsApp Deal", "WhatsApp"),
    (("GAMBLE",), "Google", "Google Bought YouTube for $1.65 Billion", "YouTube"),
    (("GAMBLE",), "Red Bull", "Red Bull Stratos: A Drink Company in Space", "Red Bull Stratos"),
    (("GAMBLE",), "FedEx", "The Founder Who Saved FedEx at a Blackjack Table", "FedEx"),
    (("GAMBLE",), "Amazon", "Amazon Prime: Free Shipping That Should Have Lost Money", "Amazon Prime"),
    (("GAMBLE",), "Tesla", "Tesla's Roadster: A Startup Building a Car", "Tesla Roadster (first generation)"),
    (("GAMBLE",), "Boeing", "The Boeing 747: The Plane That Nearly Broke Boeing", "Boeing 747"),
    (("GAMBLE",), "Netflix", "Netflix Bet $100 Million on House of Cards", "House of Cards (American TV series)"),
    (("GAMBLE",), "SpaceX", "SpaceX's Fourth Launch: The Last Rocket Musk Could Afford", "Falcon 1"),
    (("GAMBLE",), "Nike", "Nike Signed a Rookie Named Michael Jordan", "Air Jordan"),
    (("GAMBLE",), "Ford", "The $5 Workday That Shocked Henry Ford's Rivals", "Ford Motor Company"),

    # THE RISE
    (("RISE",), "Nike", "Blue Ribbon Sports: Nike Started Selling Shoes From a Car", "Nike, Inc."),
    (("RISE",), "Google", "The Garage Where Google Started", "History of Google"),
    (("RISE",), "Amazon", "Amazon Started as a Bookstore in a Garage", "History of Amazon"),
    (("RISE",), "McDonald's", "The Speedee System: How Two Brothers Invented Fast Food", "Richard and Maurice McDonald"),
    (("RISE",), "IKEA", "IKEA's Flat Pack Started With a Table Leg", "IKEA"),
    (("RISE",), "Spanx", "Spanx: $5,000 and a Pair of Cut Pantyhose", "Spanx"),
    (("RISE",), "Dollar Shave Club", "The $4,500 Video That Sold for $1 Billion", "Dollar Shave Club"),
    (("RISE",), "Zoom", "Zoom: From Startup to Verb in One Year", "Zoom Communications"),
    (("RISE",), "Rolex", "Rolex and the First Waterproof Watch", "Rolex"),
    (("RISE",), "Walmart", "Sam Walton's Five-and-Dime", "Walmart"),
    (("RISE",), "Coca-Cola", "Coca-Cola Sold Nine Drinks a Day in Its First Year", "History of Coca-Cola"),
    (("RISE",), "Toyota", "The Toyota Way: A Loom Maker Builds Cars", "Toyota"),
    (("RISE",), "Nintendo", "Nintendo Sold Playing Cards for 70 Years", "History of Nintendo"),
    (("RISE",), "Samsung", "Samsung Started by Selling Dried Fish", "Samsung"),

    # THE HIDDEN MACHINE
    (("MACHINE",), "McDonald's", "McDonald's Is Really a Real Estate Company", "McDonald's"),
    (("MACHINE",), "Costco", "Costco Makes Its Money on Membership Cards", "Costco"),
    (("MACHINE",), "Gillette", "The Razor and Blades Trick", "Razor and blades model"),
    (("MACHINE",), "Google", "How Google's Ad Auction Really Works", "Google Ads"),
    (("MACHINE",), "Visa", "Visa Never Lends You a Cent", "Visa Inc."),
    (("MACHINE",), "Ticketmaster", "Why Ticketmaster Fees Are So High", "Ticketmaster"),
    (("MACHINE",), "De Beers", "A Diamond Is Forever: The Slogan That Built a Market", "De Beers"),
    (("MACHINE",), "Apple", "The App Store's 30% Cut", "App Store (Apple)"),
    (("MACHINE",), "Spotify", "Spotify Pays Artists Fractions of a Cent", "Spotify"),
    (("MACHINE",), "Nespresso", "Nespresso Sells the Machine to Sell the Pods", "Nespresso"),

    # THE NUMBERS / THE ABSURD DETAIL
    (("NUMBERS",), "Bitcoin", "The Man Who Paid 10,000 Bitcoin for Two Pizzas", "Bitcoin"),
    (("NUMBERS",), "Apple", "Ronald Wayne Sold 10% of Apple for $800", "Ronald Wayne"),
    (("ABSURD",), "Michelin", "Why a Tire Company Gives Stars to Restaurants", "Michelin Guide"),
    (("ABSURD",), "Guinness", "The Guinness Book Started With a Bar Argument", "Guinness World Records"),
    (("ABSURD",), "Lamborghini", "Lamborghini Started Because Ferrari Insulted a Tractor Maker", "Lamborghini"),
    (("ABSURD",), "Nokia", "Nokia Started as a Paper Mill", "Nokia"),
    (("ABSURD",), "Play-Doh", "Play-Doh Was Wallpaper Cleaner", "Play-Doh"),
    (("ABSURD",), "Bubble Wrap", "Bubble Wrap Was Supposed to Be Wallpaper", "Bubble wrap"),
    (("ABSURD",), "Listerine", "Listerine Was a Floor Cleaner Before It Was Mouthwash", "Listerine"),
    (("ABSURD",), "Coca-Cola", "Fanta Was Invented in Wartime Germany", "Fanta"),
    (("ABSURD",), "Hershey", "Hershey's Chocolate Bar Went to War", "Hershey's"),
    (("NUMBERS",), "Pepsi", "The Harrier Jet Lawsuit: 7 Million Pepsi Points", "Leonard v. Pepsico, Inc."),
    (("NUMBERS",), "Wendy's", "Where's the Beef? The Ad That Sold Burgers", "Where's the beef?"),

    # more seeds (added 13 Dec 2026), so the scout is rarely needed for months
    (("MISTAKE", "WRONG"), "Volkswagen", "Dieselgate: The Software That Cheated the Test", "Volkswagen emissions scandal"),
    (("COLLAPSE", "MISTAKE"), "Boeing", "The 737 MAX: The Shortcut That Grounded a Fleet", "Boeing 737 MAX groundings"),
    (("COLLAPSE",), "Nikola", "Nikola: The Truck That Rolled Downhill", "Nikola Corporation"),
    (("COLLAPSE",), "Silicon Valley Bank", "The 48-Hour Bank Run on Silicon Valley Bank", "Collapse of Silicon Valley Bank"),
    (("COLLAPSE",), "Fyre", "Fyre Festival: Luxury Promised, Cheese Sandwiches Delivered", "Fyre Festival"),
    (("COLLAPSE",), "Tower Records", "Tower Records: The Store That Never Saw Napster Coming", "Tower Records"),
    (("COLLAPSE",), "Napster", "Napster: 80 Million Users and No Business", "Napster"),
    (("COLLAPSE",), "Vine", "Vine: The Six-Second App Twitter Shut Down", "Vine (service)"),
    (("COLLAPSE",), "Hostess", "The Twinkie That Came Back From the Dead", "Hostess Brands"),
    (("COLLAPSE",), "Compaq", "Compaq: The PC Giant That Got Swallowed", "Compaq"),
    (("COLLAPSE",), "Palm", "Palm: The Phone Company Before the iPhone", "Palm, Inc."),
    (("COLLAPSE",), "Friendster", "Friendster: The First Social Network", "Friendster"),
    (("COLLAPSE",), "Kodak", "Kodak's Bankruptcy in 2012", "Eastman Kodak"),
    (("COLLAPSE",), "Lucent", "Lucent: From Market Darling to Merger", "Lucent"),
    (("MISTAKE",), "AOL", "The AOL-Time Warner Merger", "AOL"),
    (("MISTAKE",), "Microsoft", "Microsoft Bought Nokia's Phones, Then Wrote It Off", "Microsoft Mobile"),
    (("MISTAKE",), "eBay", "eBay Bought Skype and Sold It Back", "Skype"),
    (("MISTAKE",), "Yahoo", "Yahoo Paid $1.1 Billion for Tumblr", "Tumblr"),
    (("MISTAKE",), "Mattel", "Mattel's $3.5 Billion Learning Company Deal", "The Learning Company"),
    (("MISTAKE",), "Quaker Oats", "Quaker Bought Snapple and Lost $1.4 Billion", "Snapple"),
    (("MISTAKE",), "Sony", "The Rootkit Hidden on Sony's Music CDs", "Sony BMG copy protection rootkit scandal"),
    (("WRONG",), "Gap", "Gap's New Logo Lasted One Week", "Gap Inc."),
    (("WRONG",), "Tropicana", "Tropicana's Carton Redesign That Lost Millions", "Tropicana Products"),
    (("WRONG",), "Bic", "Bic for Her: The Pens for Women Nobody Asked For", "Société Bic"),
    (("WRONG",), "Harley-Davidson", "Harley-Davidson Perfume", "Harley-Davidson"),
    (("WRONG",), "Cheetos", "Cheetos Lip Balm and Other Brand Stretches", "Cheetos"),
    (("WRONG",), "Coca-Cola", "OK Soda: The Cola for Grumpy Teenagers", "OK Soda"),
    (("WRONG",), "Pepsi", "The Pepsi Ad That Ended a Protest With a Can", "Live for Now"),
    (("WRONG",), "McDonald's", "McDonald's Monopoly: The Game That Was Rigged", "McDonald's Monopoly"),
    (("WRONG",), "Walkers", "Walkers' Selfie Campaign That Went Wrong", "Walkers (snack foods)"),
    (("COMEBACK",), "IBM", "IBM: The Elephant That Learned to Dance", "IBM"),
    (("COMEBACK",), "Continental Airlines", "From Worst to First: Continental Airlines", "Continental Airlines"),
    (("COMEBACK",), "Taco Bell", "Taco Bell's Comeback With the Doritos Locos Taco", "Doritos Locos Tacos"),
    (("COMEBACK",), "Burberry", "Burberry Took Back Its Check Pattern", "Burberry"),
    (("COMEBACK",), "Gucci", "Gucci: From Family Feud to Fashion Giant", "Gucci"),
    (("COMEBACK",), "Converse", "Converse: Bankrupt Shoe, Iconic Brand", "Converse (shoe company)"),
    (("COMEBACK",), "Xbox", "The Red Ring of Death That Cost Microsoft $1 Billion", "Xbox 360 technical problems"),
    (("COMEBACK",), "Delta Air Lines", "Delta Came Out of Bankruptcy Bigger", "Delta Air Lines"),
    (("RIVALRY",), "Coca-Cola", "The Cola Wars", "Cola wars"),
    (("RIVALRY",), "Visa", "Visa vs Mastercard vs the Merchants", "Mastercard"),
    (("RIVALRY",), "Apple", "Apple vs Samsung: The Patent War", "Apple Inc. v. Samsung Electronics Co."),
    (("RIVALRY",), "Hertz", "Avis: We Try Harder", "Avis Car Rental"),
    (("RIVALRY",), "Duracell", "Duracell vs Energizer: The Bunny War", "Energizer Bunny"),
    (("RIVALRY",), "Edison", "The War of the Currents", "War of the currents"),
    (("RIVALRY",), "Hasbro", "Barbie vs Bratz: The Doll Lawsuit", "Bratz"),
    (("RIVALRY",), "Marvel", "Marvel vs DC: The Superhero War", "DC Comics"),
    (("GAMBLE",), "Apple", "The iPhone Was Built in Secret in 2007", "IPhone (1st generation)"),
    (("GAMBLE",), "Netflix", "Netflix's Price Hike That Nearly Broke It", "Netflix"),
    (("GAMBLE",), "Amazon", "Amazon Web Services: Selling Its Spare Servers", "Amazon Web Services"),
    (("GAMBLE",), "Nintendo", "The Nintendo Switch Bet After the Wii U Flop", "Wii U"),
    (("GAMBLE",), "Sony", "The PlayStation Was Born From a Nintendo Betrayal", "PlayStation (console)"),
    (("GAMBLE",), "Tesla", "Tesla's Gigafactory Bet", "Gigafactory Nevada"),
    (("GAMBLE",), "Disney", "Disney Bought Marvel for $4 Billion", "Marvel Entertainment"),
    (("GAMBLE",), "Disney", "Disney Bought Lucasfilm and Star Wars", "Lucasfilm"),
    (("RISE",), "Dyson", "Dyson Made 5,127 Prototypes", "Dyson (company)"),
    (("RISE",), "Ben & Jerry's", "Ben & Jerry's: Ice Cream From a Gas Station", "Ben & Jerry's"),
    (("RISE",), "Red Bull", "Red Bull Started as a Thai Truck Drivers' Drink", "Krating Daeng"),
    (("RISE",), "Patagonia", "Patagonia: Don't Buy This Jacket", "Patagonia, Inc."),
    (("RISE",), "Shein", "Shein: The Fashion Giant You Never Saw Coming", "Shein"),
    (("RISE",), "Duolingo", "Duolingo: The Owl That Turned Lessons Into Streaks", "Duolingo"),
    (("RISE",), "Supreme", "Supreme: The Skate Shop That Sold a Brick", "Supreme (brand)"),
    (("RISE",), "Canva", "Canva Was Rejected by 100 Investors", "Canva"),
    (("MACHINE",), "Disney", "Disney Parks Make the Money, Not the Movies", "Disney Experiences"),
    (("MACHINE",), "Ryanair", "Ryanair Makes Money on Everything but the Seat", "Ryanair"),
    (("MACHINE",), "HP", "Why Printer Ink Costs More Than Champagne", "Inkjet printing"),
    (("MACHINE",), "Valve", "Steam: The Store That Prints Money", "Steam (service)"),
    (("MACHINE",), "Uber", "Surge Pricing: How Uber Sets the Price", "Uber"),
    (("MACHINE",), "Starbucks", "Starbucks Is a Bank: The Gift Card Float", "Starbucks"),
    (("NUMBERS",), "Coca-Cola", "The Coca-Cola Recipe in a Bank Vault", "Coca-Cola formula"),
    (("NUMBERS",), "Rolex", "The $17.8 Million Paul Newman Rolex", "Rolex Daytona"),
    (("ABSURD",), "Nintendo", "Nintendo Ran Love Hotels and a Taxi Company", "History of Nintendo"),
    (("ABSURD",), "Peugeot", "Peugeot Made Pepper Mills Before Cars", "Peugeot"),
    (("ABSURD",), "Samsung", "Samsung Built the Tallest Building on Earth", "Burj Khalifa"),
    (("ABSURD",), "IKEA", "IKEA's Meatballs Were a Trick to Keep You Shopping", "IKEA"),
    (("ABSURD",), "Heinz", "Heinz 57 Was Never 57 Varieties", "Heinz 57"),
    (("ABSURD",), "Kleenex", "Kleenex Was Made to Remove Makeup", "Kleenex"),
    (("ABSURD",), "WD-40", "WD-40 Got Its Name From 39 Failures", "WD-40"),
    (("ABSURD",), "Slinky", "The Slinky Was a Ship Spring", "Slinky"),
    # THE STRANGE MOVE: somebody did something with money that looked insane; the reason is held back (29 Dec 2026). The second word is what viewers
    # recognise, not a brand: it stands on the cover and is said in the first scene
    (("STRANGE",), "Pudding", "The Man Who Bought 12,000 Puddings to Fly for Free", "David Phillips (entrepreneur)"),
    (("STRANGE",), "Lottery", "The Retired Couple Who Found a Hole in the Lottery", "Cash WinFall"),
    (("STRANGE",), "Eiffel Tower", "The Man Who Sold the Eiffel Tower and Came Back to Sell It Again", "Victor Lustig"),
    (("STRANGE",), "Pixels", "The Student Who Sold a Million Pixels for a Dollar Each", "The Million Dollar Homepage"),
    (("STRANGE",), "Paperclip", "The Man Who Traded One Red Paperclip for a House", "One red paperclip"),
    (("STRANGE",), "Airline ticket", "The Airline That Sold Unlimited First-Class Flights for Life", "AAirpass"),
    (("STRANGE",), "Coal", "The Man Who Shipped Coal to a Coal Town and Got Rich", "Timothy Dexter"),
    (("STRANGE",), "Fake country", "The Man Who Sold Land in a Country That Did Not Exist", "Gregor MacGregor"),
    (("STRANGE",), "Ice", "The Man Who Shipped Ice to the Caribbean", "Frederic Tudor"),
    (("STRANGE",), "Game show", "The Ice Cream Truck Driver Who Memorized a Game Show", "Michael Larson"),
    (("STRANGE",), "Salad oil", "The Tanks of Salad Oil That Were Full of Water", "Salad oil scandal"),
    (("STRANGE",), "Brooklyn Bridge", "The Man Who Kept Selling the Brooklyn Bridge", "George C. Parker"),
    (("STRANGE",), "Potatoes", "Why He Put Guards Around His Potatoes", "Antoine-Augustin Parmentier"),
    (("STRANGE",), "Rat tails", "The City That Paid for Rat Tails and Got More Rats", "Great Hanoi Rat Massacre"),
    (("STRANGE",), "Silk", "The Monks Who Hid a Fortune Inside Their Walking Sticks", "Smuggling of silkworm eggs into the Byzantine Empire"),
    (("STRANGE",), "Tea", "The Man Who Shaved His Head to Steal China's Tea", "Robert Fortune"),
    (("STRANGE",), "Aluminum", "When Aluminum Was Worth More Than Gold", "History of aluminium"),
    (("STRANGE",), "Purple", "The Teenager Who Made Purple by Accident", "William Henry Perkin"),
    (("STRANGE",), "Fake town", "The Fake Town on a Map That Became Real", "Agloe, New York"),
    (("STRANGE",), "Stone money", "The Island Where Money Is Too Heavy to Move", "Rai stones"),
    (("STRANGE",), "Golden egg", "The Scrap Dealer Who Almost Melted a Fortune", "Third Imperial Egg"),
    (("STRANGE",), "Old wine", "The Man Who Made Old Wine in His Kitchen", "Rudy Kurniawan"),
    (("STRANGE",), "Banana", "Why Somebody Paid Millions for a Banana on a Wall", "Comedian (artwork)"),
    (("STRANGE",), "Diamond", "Why He Sent the World's Most Famous Diamond by Mail", "Hope Diamond"),
    (("STRANGE",), "Rubber", "The Man Who Took 70,000 Seeds and Ruined an Empire", "Henry Wickham (explorer)"),
    (("STRANGE",), "Tiny country", "The Family That Started a Country on a Rusty Sea Fort", "Principality of Sealand"),
    (("STRANGE",), "Casino", "The Man Who Broke the Bank at Monte Carlo", "Charles Wells (gambler)"),
    (("STRANGE",), "Horse", "The Horse That Could Do Math and Fooled the Experts", "Clever Hans"),
    (("STRANGE",), "Chess machine", "The Chess Machine With a Man Inside", "Mechanical Turk"),
    # THE EVERYDAY QUESTION: everybody has met it, nobody knows why (27 Dec 2026)
    (("EVERYDAY",), "Airlines", "Why Airlines Sell More Tickets Than Seats", "Overselling"),
    (("EVERYDAY",), "Casinos", "Why Casinos Are Built So You Forget the Time", "Casino"),
    (("EVERYDAY",), "Loyalty cards", "Why Shops Pay You to Carry Their Loyalty Card", "Loyalty program"),
    (("EVERYDAY",), "Shopping carts", "Why Shoppers Refused the First Shopping Carts", "Shopping cart"),
    (("EVERYDAY",), "Light bulbs", "Why Light Bulb Makers Agreed on Bulbs That Die Sooner", "Phoebus cartel"),
    (("EVERYDAY",), "Self-checkout", "Why Stores Let You Do the Cashier's Job", "Self-checkout"),
    (("EVERYDAY",), "Shopping malls", "Why the Man Who Invented the Mall Ended Up Hating It", "Victor Gruen"),
    (("EVERYDAY",), "Drive-throughs", "Why Fast Food Chains Would Rather Sell Through a Window", "Drive-through"),
    (("EVERYDAY",), "Self storage", "Why Empty Storage Rooms Became Big Business", "Self storage"),
    (("EVERYDAY",), "Vending machines", "Why Vending Machines Never Went Away", "Vending machine"),
    (("EVERYDAY",), "Bottled water", "Why People Pay for Water That Is Almost Free", "Bottled water"),
    (("EVERYDAY",), "Gift cards", "Why Stores Love Gift Cards Nobody Uses", "Gift card"),
    (("EVERYDAY",), "Parking meters", "Why You Have to Pay to Park on the Street", "Parking meter"),
    (("EVERYDAY",), "Duty-free shops", "Why Airports Make You Walk Through a Shop", "Duty-free shop"),
    (("EVERYDAY",), "Glasses", "Why So Many Glasses Come From One Company", "Luxottica"),
    (("EVERYDAY",), "Elevator music", "Why Shops Play Music You Never Notice", "Muzak"),
    (("EVERYDAY",), "Price tags", "Why Prices End in 99 Cents", "Psychological pricing"),
    (("EVERYDAY",), "Airline food", "Why Airline Food Got Smaller and Smaller", "Airline meal"),
    (("EVERYDAY",), "Tipping", "Why Americans Tip and Other Countries Do Not", "Gratuity"),
    (("EVERYDAY",), "Barcodes", "Why Every Product Has Black Stripes", "Barcode"),
    (("EVERYDAY",), "Supermarkets", "Why Supermarkets Let You Take the Food Yourself", "Supermarket"),
    (("EVERYDAY",), "Movie popcorn", "Why Movie Theaters Really Sell Popcorn", "Popcorn"),
    (("EVERYDAY",), "Buffets", "Why All-You-Can-Eat Buffets Do Not Go Broke", "Buffet"),
    (("EVERYDAY",), "Credit cards", "Why Credit Card Companies Give You Money Back", "Credit card"),
]

# Christmas stories: from 10 to 31 December they come first, whatever the day's angle (viewers search for them)
SEASONAL = [
    (("XMAS", "ABSURD"), "Montgomery Ward", "Rudolph Was a Department Store Giveaway", "Rudolph the Red-Nosed Reindeer"),
    (("XMAS", "RISE"), "Coca-Cola", "How Coca-Cola Ads Shaped the Modern Santa", "Haddon Sundblom"),
    (("XMAS", "WRONG"), "Coleco", "The Cabbage Patch Kids Riots of 1983", "Cabbage Patch Kids"),
    (("XMAS", "NUMBERS"), "Tyco", "Tickle Me Elmo: The Toy People Fought Over", "Tickle Me Elmo"),
    (("XMAS", "RISE"), "Tiger Electronics", "The Furby Craze That Sold Millions", "Furby"),
    (("XMAS", "MACHINE"), "Walmart", "Why Black Friday Is Called Black Friday", "Black Friday (shopping)"),
    (("XMAS", "RISE"), "CCA and B", "The Elf on the Shelf: A Self-Published Book Turned Empire", "The Elf on the Shelf"),
]


# Neighbour niches for the channel strategist (strategy.py): same viewers, a slightly different shelf.
# Same format: (angles, brand, topic, Wikipedia title). Topics carry no numbers or years on purpose: the
# research adds the exact ones (a wrong number in a topic makes a true story fail the check).
NICHE_SEEDS = {
    "products": [
        (("ABSURD", "RISE"), "3M", "The Glue That Failed and Became the Post-it Note", "Post-it Note"),
        (("ABSURD", "RISE"), "Velcro", "A Dog Walk Full of Burrs Invented Velcro", "Velcro"),
        (("ABSURD", "RISE"), "Kellogg's", "Corn Flakes Began as a Kitchen Accident", "Corn flakes"),
        (("ABSURD", "RISE"), "Raytheon", "A Melted Candy Bar Led to the Microwave Oven", "Microwave oven"),
        (("ABSURD",), "Super Glue", "Super Glue Was Rejected Before It Stuck", "Cyanoacrylate"),
        (("ABSURD",), "Wham-O", "The Frisbee Got Its Name From a Pie Company", "Frisbee"),
        (("ABSURD", "MACHINE"), "Monopoly", "Monopoly Was Invented to Warn Against Monopolies", "The Landlord's Game"),
        (("RISE",), "Rubik's Cube", "The Rubik's Cube Was Built as a Teaching Tool", "Rubik's Cube"),
        (("ABSURD", "RISE"), "Barbie", "Barbie Was Based on a German Gag Doll", "Bild Lilli doll"),
        (("ABSURD",), "Pringles", "The Pringles Can Designer Was Buried in One", "Pringles"),
        (("ABSURD",), "DuPont", "Teflon Was Discovered by Accident", "Polytetrafluoroethylene"),
        (("ABSURD", "RISE"), "Silly Putty", "Silly Putty Was a Failed War Rubber", "Silly Putty"),
        (("ABSURD",), "Etch A Sketch", "The Etch A Sketch Nobody Wanted at First", "Etch A Sketch"),
        (("RISE",), "Mars", "M&M's Were Made for Soldiers", "M&M's"),
        (("RISE",), "Johnson & Johnson", "The Band-Aid Was Invented for His Wife's Kitchen Cuts", "Band-Aid"),
        (("RISE", "ABSURD"), "Nestle", "The Chocolate Chip Cookie Was Traded for Free Chocolate", "Chocolate chip cookie"),
        (("RISE", "MACHINE"), "Tupperware", "Tupperware Only Sold When It Left the Shops", "Tupperware Brands"),
        (("ABSURD",), "Mattel", "Mr. Potato Head Came Without a Potato", "Mr. Potato Head"),
        (("ABSURD", "RISE"), "Super Soaker", "A NASA Engineer Invented the Super Soaker", "Super Soaker"),
        (("RISE",), "Hula hoop", "The Hula Hoop Craze That Sold Millions in Months", "Hula hoop"),
    ],
    "marketing": [
        (("GAMBLE", "RISE"), "Apple", "The '1984' Ad That Aired Nationally Only Once", "1984 (advertisement)"),
        (("RISE",), "California Milk Processor Board", "'Got Milk?' Sold Milk by Taking It Away", "Got Milk?"),
        (("RISE", "GAMBLE"), "Volkswagen", "'Think Small': The Ad That Made the Beetle Cool", "Think Small"),
        (("RISE",), "Coca-Cola", "'I'd Like to Buy the World a Coke' Was Written in an Airport", "Hilltop (advertisement)"),
        (("RISE", "GAMBLE"), "Dove", "Dove's Real Beauty Campaign", "Dove Campaign for Real Beauty"),
        (("RISE",), "Coca-Cola", "Share a Coke: Names on Bottles", "Share a Coke"),
        (("ABSURD",), "Michelin", "The Michelin Man Was Born From a Pile of Tyres", "Bibendum"),
        (("RISE",), "Apple", "'Think Different': The Ad That Saved Apple's Image", "Think different"),
        (("WRONG", "ABSURD"), "Taco Bell", "The Taco Bell Chihuahua", "Gidget (dog)"),
        (("RISE", "MACHINE"), "GEICO", "How a Gecko Sold Car Insurance", "GEICO"),
    ],
    "money": [
        (("COLLAPSE", "MACHINE"), "Charles Ponzi", "The Stamp Trick That Named the Ponzi Scheme", "Charles Ponzi"),
        (("NUMBERS", "ABSURD"), "Tulip mania", "When One Tulip Bulb Cost as Much as a House", "Tulip mania"),
        (("COLLAPSE",), "South Sea Company", "The South Sea Bubble That Ruined Isaac Newton", "South Sea Company"),
        (("COLLAPSE", "ABSURD"), "Ty Inc.", "The Beanie Babies Bubble", "Beanie Babies"),
        (("GAMBLE", "RIVALRY"), "GameStop", "The GameStop Short Squeeze", "GameStop short squeeze"),
        (("COLLAPSE", "GAMBLE"), "Long-Term Capital Management", "The Genius Fund That Almost Broke Wall Street",
         "Long-Term Capital Management"),
        (("COLLAPSE", "MISTAKE"), "Barings Bank", "One Trader Who Sank Britain's Oldest Merchant Bank", "Barings Bank"),
        (("COLLAPSE", "MACHINE"), "Madoff", "The Biggest Ponzi Scheme Ever Uncovered", "Madoff investment scandal"),
        (("COLLAPSE",), "Pets.com", "The Dot-com Bubble Burst", "Dot-com bubble"),
        (("COLLAPSE", "NUMBERS"), "Wall Street", "Black Monday: The Day the Market Fell Off a Cliff", "Black Monday (1987)"),
        (("GAMBLE", "COLLAPSE"), "Hunt brothers", "The Brothers Who Tried to Corner the World's Silver", "Silver Thursday"),
        (("COLLAPSE",), "Mt. Gox", "Mt. Gox: The Bitcoin Exchange That Lost Its Coins", "Mt. Gox"),
        (("COLLAPSE", "ABSURD"), "Bre-X", "Bre-X: The Gold Mine That Was Never There", "Bre-X"),
    ],
    "tech": [
        (("MISTAKE",), "Xerox", "Xerox Invented the Modern Computer and Let Others Profit", "PARC (company)"),
        (("MISTAKE", "GAMBLE"), "IBM", "IBM Let Microsoft Keep the Rights to DOS", "IBM Personal Computer"),
        (("RISE", "GAMBLE"), "Sony", "The Walkman Nobody at Sony Wanted", "Walkman"),
        (("RISE",), "Motorola", "The Razr: The Phone Everyone Had", "Motorola Razr"),
        (("RISE",), "Commodore", "The Commodore 64: The Best-Selling Computer Ever", "Commodore 64"),
        (("RIVALRY", "ABSURD"), "Tetris", "The Cold War Fight Over Who Owned Tetris", "Tetris"),
        (("WRONG", "MISTAKE"), "Sinclair", "The Sinclair C5: The Electric Car Too Early to Survive", "Sinclair C5"),
        (("RISE",), "Nintendo", "The Game Boy Beat Better Screens", "Game Boy"),
        (("WRONG",), "Mattel", "The Power Glove: Cool on TV, Useless at Home", "Power Glove"),
        (("MISTAKE",), "Apple", "The Apple Lisa: Too Expensive to Sell", "Apple Lisa"),
        (("COLLAPSE", "GAMBLE"), "Iridium", "Iridium: The Satellite Phone That Went Bankrupt", "Iridium Communications"),
        (("GAMBLE", "COLLAPSE"), "Concorde", "Concorde: Faster Than Sound, Slower Than Profit", "Concorde"),
    ],
}


def niche_pool(niche):
    """All seeds of one niche (the core niche is SEEDS)."""
    return list(SEEDS) if niche in (None, "", "business") else list(NICHE_SEEDS.get(niche, []))


def angle_key(angle):
    """'THE BIG MISTAKE: ...' -> 'MISTAKE'; 'WENT HILARIOUSLY WRONG: ...' -> 'WRONG'."""
    head = str(angle or "").split(":")[0].upper()
    for key in ("EVERYDAY", "STRANGE", "MISTAKE", "WRONG", "COLLAPSE", "COMEBACK", "RIVALRY", "GAMBLE", "RISE", "MACHINE", "NUMBERS",
                "ABSURD"):
        if key in head:
            return key
    return ""


# What people search for right now, from YouTube Studio > Trends (the API cannot read that tab; added by hand
# on 20 Dec 2026). These stories go first (after the Christmas ones) until TRENDING_UNTIL, then they simply
# rejoin the normal mix.
TRENDING_UNTIL = "2027-02-15"
TRENDING_SEARCHES = ["blockbuster late fees stories", "self publishing children's books",
                     "business success stories and entrepreneurs", "millionaire stories"]
TRENDING = [
    (("MISTAKE", "NUMBERS"), "Blockbuster", "Blockbuster's Late-Fee Money Machine and the No-More-Late-Fees Backfire",
     "Blockbuster LLC"),
    (("RISE", "ABSURD"), "Peter Rabbit", "Beatrix Potter Printed Peter Rabbit Herself After Publishers Said No",
     "The Tale of Peter Rabbit"),
    (("RISE",), "Spanx", "Spanx: $5,000 and a Pair of Cut Pantyhose", "Spanx"),
    (("COMEBACK",), "Airbnb", "Airbnb's Cereal Boxes That Kept the Lights On", "Airbnb"),
    (("RISE",), "Dollar Shave Club", "The $4,500 Video That Sold for $1 Billion", "Dollar Shave Club"),
]


def trending_now(day=None):
    import datetime
    day = day or datetime.date.today()
    return str(day) <= TRENDING_UNTIL


# Good stories, but a stranger does not know the name. A long video has time to explain it, a Short has one second (26 Dec 2026: the Short
# about Webvan was seen 116 times in 15 hours; KFC, Toyota, Kodak and Elmo reached about 1,200 each).
LITTLE_KNOWN = {x.lower() for x in (
    "Barings Bank", "Borders", "Bre-X", "CCA and B", "California Milk Processor Board", "Charles Ponzi", "Circuit City", "Coleco", "Commodore", "Compaq",
    "Continental Airlines", "Decca Records", "Excite", "Friendster", "Hunt brothers", "Iridium", "Juicero", "Long-Term Capital Management", "Lucent",
    "Montgomery Ward", "Mt. Gox", "Nikola", "Palm", "Pets.com", "Quibi", "Raytheon", "Sinclair", "South Sea Company", "Tiger Electronics", "Tower Records",
    "Tulip mania", "Tyco", "Webvan", "Wham-O", "Wirecard")}


def candidates(angle, used, is_repeat, day_seed=0, limit=3, niche="business", known_first=False):
    """Unused seeds for this angle (topic and brand not used recently), a different order each day.
    Outside the core niche the angle is only a preference (a neighbour niche has fewer stories).
    Returns [{'topic', 'brand', 'wiki'}]."""
    import datetime
    import random
    key = angle_key(angle)
    if key in ("EVERYDAY", "STRANGE"):          # (these stories live in the core list, whatever today's shelf is)
        niche = "business"
    base = niche_pool(niche)
    pool = [s for s in base if key in s[0]] or []
    if niche not in (None, "", "business"):
        rest = [s for s in base if s not in pool]
        random.Random(day_seed + 1).shuffle(rest)
        pool = pool + rest
    rnd = random.Random(day_seed)
    if niche in (None, "", "business"):
        rnd.shuffle(pool)
    day = datetime.date.fromordinal(day_seed) if day_seed > 700000 else None
    try:  # brands that are watched in business-story videos on YouTube this week (yt_trends.py) go first
        import yt_trends
        hot = {b.lower() for b in yt_trends.trending_brands(day)}
    except Exception:  # noqa: BLE001
        hot = set()
    if hot:
        pool = [s for s in pool if s[1].lower() in hot] + [s for s in pool if s[1].lower() not in hot]
    if niche in (None, "", "business") and trending_now(day):
        pool = [t for t in TRENDING if key in t[0]] + [s for s in pool if s not in TRENDING]
    if day and day.month == 12 and 10 <= day.day <= 22 and niche in (None, "", "business"):
        pool = [s for s in SEASONAL if "Black Friday" not in s[2]] + pool  # before Christmas the Christmas stories go first
    if day and day.month == 11 and day.day >= 12 and niche in (None, "", "business"):
        pool = [s for s in SEASONAL if "Black Friday" in s[2]] + pool
    if known_first:       # (the order stays as it is, only the little known names wait at the end)
        pool = sorted(pool, key=lambda s: s[1].lower() in LITTLE_KNOWN)
    out = []
    for _angles, brand, topic, wiki in pool:
        # a trending search may reuse a brand sooner (a DIFFERENT story: the topic check still applies)
        window = 10 if (_angles, brand, topic, wiki) in TRENDING else 45
        if is_repeat(topic, brand, used, brand_window=window) or is_repeat(wiki, brand, used, brand_window=0):
            continue
        out.append({"topic": topic, "brand": brand, "wiki": wiki, "angles": list(_angles)})
        if len(out) >= limit:
            break
    return out


def fit_angle(angle, pick, angles):
    """The story's own angle when the day's angle does not fit the seed (18 Dec 2026: a Christmas seed tagged
    RISE was told as 'THE COMEBACK: a company that almost died' - Coca-Cola never almost died)."""
    tags = [t for t in (pick or {}).get("angles") or [] if t != "XMAS"]
    if not tags or angle_key(angle) in tags:
        return angle
    return next((a for a in angles if angle_key(a) == tags[0]), angle)
