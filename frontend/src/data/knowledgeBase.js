// Kennisbank — artikelen (Microsoft-Docs-stijl index → volledige pagina).
// Voeg hier eenvoudig nieuwe onderwerpen toe: { id, icon, emoji, grad,
//   title:{nl,en}, tagline:{nl,en}, intro:{nl,en}, sections:[{title:{nl,en}, body:{nl,en}, tip:{nl,en}}] }
import { Link2, Mail, Gauge, Star } from "lucide-react";

const docsHoe = (nl, en) => ({ nl, en });

export const KB_ARTICLES = [
  {
    id: "vindbaar-via-backlinks",
    icon: Link2,
    emoji: "🔗",
    grad: "from-emerald-500 to-teal-500",
    title: docsHoe("Vindbaar worden via backlinks", "Get found via backlinks"),
    tagline: docsHoe("Links naar je website zijn stemmen — zo bouw je er bewust aan.", "Links to your site are votes — build them the right way."),
    intro: docsHoe(
      "Beter vindbaar worden begint vaak met één vraag: hoe komen anderen écht bij je terecht? Naast goede teksten telt vooral wat andere websites over jou zeggen. Een link van een betrouwbare website naar jouw site werkt als een aanbeveling: Google ziet het als een signaal dat je relevant bent en zet je (langzaam) hoger. Deze gids legt uit hoe je dat in duidelijke stappen aanpakt — zonder trucjes, voor elk type bedrijf.",
      "Getting found often starts with one question: how do people actually reach you? Besides good copy, what matters is what other websites say about you. A link from a trustworthy site to yours works like a recommendation: Google sees it as a signal that you are relevant and slowly ranks you higher. This guide shows you how to do it in clear steps — no tricks, for any business."
    ),
    download_pdf: "/documents/kennisbank-backlinks.pdf",
    sections: [
      {
        title: docsHoe("Wat zijn backlinks en waarom tellen ze?", "What are backlinks and why do they matter?"),
        body: docsHoe(
          "Een backlink is een klikbare link van een andere website naar die van jou. Elke link is als een stem in Google's ogen: hoe meer én hoe betrouwbaarder de stemmen, hoe groter de kans dat je omhoog gaat in de zoekresultaten. Kwaliteit wint van kwantiteit: één link van een geloofwaardige, relevante site doet meer dan tien rommelige linkjes. Daarom bouw je ze bewust, geduldig en oprecht op.",
          "A backlink is a clickable link from another website to yours. Every link is like a vote in Google's eyes: the more and the more trustworthy the votes, the higher your chances of ranking. Quality beats quantity: one credible, relevant link outweighs ten messy ones. That's why you build them deliberately, patiently and honestly."
        ),
        tip: docsHoe("Denk in relaties, niet in trucs: een link die iemand met overtuiging plaatst, is de link die werkt.", "Think relationships, not tricks: a link someone places with conviction is the one that works.")
      },
      {
        title: docsHoe("Stap 1 · Profielen gelijkmaken", "Step 1 · Align your profiles"),
        body: docsHoe(
          "Zorg dat je bedrijfsgegevens overal wàt je ook wijkt: naam, adres, telefoonnummer, e-mail, website en openingstijden zijn op elke plek hetzelfde. Dat geldt voor je Google-profiel, je website, je socials én bedrijvengidsen. Zet je website en telefoonnummer ook in je bio. Tegenstrijdige gegevens doen Google twijfelen en kosten betrouwbaarheid.",
          "Make your details identical everywhere: name, address, phone, email, website and opening hours — the same on every platform. That covers your Google profile, your website, your socials and directories. Also put your website and phone in your bio. Conflicting details make Google doubt you and cost trust."
        ),
        tip: docsHoe("Begin bij je Google-profiel en werk van daaruit alle andere plekken bij.", "Start with your Google profile and update every other place from there.")
      },
      {
        title: docsHoe("Stap 2 · Registreer in relevante gidsen", "Step 2 · Register in relevant directories"),
        body: docsHoe(
          "Meld je bedrijf aan op de plekken waar klanten je zoeken: de Kamer van Koophandel, Google en een paar goed relevante (sector)gidsen — telkens met een duidelijke categorie en een link naar je website. Kies kwaliteit boven kwantiteit: drie of vier sterke registraties zijn al genoeg om te beginnen, en je bouwt rustig verder.",
          "List your business where clients look: the Chamber of Commerce, Google and a few strongly relevant (niche) directories — each with a clear category and a link to your website. Choose quality over quantity: three or four strong listings are enough to start, then build up calmly."
        ),
        tip: docsHoe("Vul alles consequent en volledig in — een half afgemaakt profiel werkt averechts.", "Fill everything consistently and completely — a half-finished profile backfires.")
      },
      {
        title: docsHoe("Stap 3 · Vraag om een vermelding", "Step 3 · Ask for a mention"),
        body: docsHoe(
          "Een vermelding in relevante media, blogs of nieuws-sites levert vaak een waardevolle link én zichtbaarheid op. Stuur een kort, vriendelijk bericht met een kant-en-klare voorbeeldtekst: je verhaal in een paar zinnen, waarom het bijzonder is, en je website erbij. Maak het de redactie zo makkelijk mogelijk om zich te plaatsen.",
          "A mention in relevant media, blogs or news sites often earns a valuable link and visibility. Send a short, friendly message with a ready-to-paste sample: your story in a few sentences, why it's special, and your website. Make it as easy as possible for the editor to publish."
        ),
        tip: docsHoe("Een concreet, herkenbaar verhaal wordt sneller opgepakt dan een algemene pitch.", "A concrete, relatable story gets picked up faster than a generic pitch.")
      },
      {
        title: docsHoe("Stap 4 · Kruislinks met andere bedrijven", "Step 4 · Cross-links with other businesses"),
        body: docsHoe(
          "Wissel links uit met drie tot vijf zaken die elkaar aanvullen in plaats van beconcurreren — bijvoorbeeld een koffietent, sportschool of leverancier. Stel simpel voor: 'Ik zet een link naar jullie website op mijn site, zetten jullie de mijne er ook bij?' Zet de link in een relevante eigen context, zoals een pagina met handige partners.",
          "Swap links with three to five businesses that complement rather than compete with you — a café, gym or supplier, for example. Propose simply: “I'll link to your site on mine, would you link to mine too?” Place the link in relevant own context, like a useful-partners page."
        ),
        tip: docsHoe("Liever een handvol echte, persoonlijke links dan een blad aan nutteloze linkjes.", "Prefer a handful of genuine, personal links to a page of useless ones.")
      },
      {
        title: docsHoe("Stap 5 · Stimuleer oprechte reviews", "Step 5 · Gather genuine reviews"),
        body: docsHoe(
          "Reviews zijn zichtbaar bewijs voor nieuwe klanten én een extra signaal voor zoekmachines. Vraag op het juiste moment om een review — na een tevreden ervaring — en maak het makkelijk met een directe link of QR-code. Bouw op de langere termijn gestaag een gezond aantal op.",
          "Reviews are visible proof for new clients and an extra signal for search engines. Ask at the right moment — after a happy experience — and make it easy with a direct link or QR code. Build a healthy number steadily over time."
        ),
        tip: docsHoe("Reageer op elke review; dat straalt betrokkenheid uit en moedigt anderen aan.", "Reply to every review; it shows engagement and encourages others.")
      },
      {
        title: docsHoe("Stap 6 · Meten & groeien", "Step 6 · Measure & grow"),
        body: docsHoe(
          "Na een paar weken zie je of het werkt: check bijvoorbeeld met “link:jouwwebsite.nl” wie er naar je linken, of gebruik een SEO-scoretool. Houd bij welke bronnen je de beste links opleveren. Blijf daarna elke maand minstens één kwalitatieve link toevoegen — zo blijft je score net zo gezond groeien.",
          "After a few weeks you'll see whether it works: check who links to you with something like “link:yourwebsite.nl”, or use an SEO scoring tool. Track which sources bring the best links. Then keep adding at least one quality link a month so your score keeps growing healthily."
        ),
        tip: docsHoe("Volhouden wint: beter elke maand een beetje dan af en toe heel veel ineens.", "Consistency wins: doing a little every month beats doing a lot once in a while.")
      },
    ],
  },
  {
    id: "email-eigen-domein",
    icon: Mail,
    emoji: "📧",
    grad: "from-sky-500 to-blue-600",
    title: docsHoe("E-mail koppelen aan je eigen domein", "Connect email to your own domain"),
    tagline: docsHoe("Een herkenbaar mailadres als hallo@jouwdomein.nl, eenvoudig opgezet.", "A recognizable address like hello@yourdomain.com, easily set up."),
    intro: docsHoe(
      "Met een eigen domein kun je professionele e-mailadressen maken — bijvoorbeeld hallo@jouwdomein.nl — in plaats van @gmail of @hotmail. Dat oogt betrouwbaarder en je bent niet afhankelijk van één gratis provider. In vier korte stappen zit het erop.",
      "With your own domain you can create professional addresses — hello@yourdomain.com — instead of @gmail or @hotmail. It looks more trustworthy and you're not tied to a single free provider. Four short steps and you're set."
    ),
    sections: [
      {
        title: docsHoe("Koppel je domein aan mail", "Connect your domain to email"),
        body: docsHoe(
          "Je domein moet weten waar de mail naartoe moet. Je hostingprovider geeft je de juiste instellingen (in de meeste gevallen enkele DNS- of MX-records) die je in het domeindashboard instelt.",
          "Your domain needs to know where mail goes. Your hosting provider gives you the right settings (usually one or two DNS or MX records) to enter in the domain dashboard."
        )
      },
      {
        title: docsHoe("Maak een mailbox aan", "Create a mailbox"),
        body: docsHoe("Maak in het mail-beheer een adres aan, bijvoorbeeld hallo@jouwdomein.nl of info@jouwdomein.nl, met een sterk wachtwoord.", "Create an address in the mail panel, e.g. hello@yourdomain.com or info@yourdomain.com, with a strong password.")
      },
      {
        title: docsHoe("Voeg het toe aan je telefoon of computer", "Add it to your phone or computer"),
        body: docsHoe(
          "Voeg het mailadres toe in je e-mailapp met de instellingen van je provider: meestal IMAP voor binnenkomende en SMTP voor uitgaande mail, met een poortnummer en beveiliging (SSL).",
          "Add the address in your mail app with your provider's settings: usually IMAP for incoming and SMTP for outgoing mail, with a port number and SSL security."
        )
      },
      {
        title: docsHoe("Test of het werkt", "Check that it works"),
        body: docsHoe("Stuur een testmail naar je eigen adres én naar een tweede adres. Werkt het versturen maar niet ontvangen, dan zit het vrijwel altijd in de nog-niet-verwerkte DNS-instellingen — geef die even de tijd.", "Send a test to your own address and to a second one. If sending works but receiving doesn't, the DNS settings are usually still propagating — give them a moment.")
      }
    ]
  },
  {
    id: "website-sneller",
    icon: Gauge,
    emoji: "⚡",
    grad: "from-lime-500 to-green-600",
    title: docsHoe("Je website sneller maken", "Make your website faster"),
    tagline: docsHoe("Snelheid is prettig voor bezoekers én goed voor je positie.", "Speed is great for visitors and good for your ranking."),
    intro: docsHoe(
      "Een snelle website houdt bezoekers vast en doet het beter in de zoekresultaten. Je hoeft geen ingenieur te zijn om de grootste winsten te pakken — begin met deze vier punten.",
      "A fast website keeps visitors and performs better in search results. You don't need to be an engineer to grab the biggest wins — start with these four points."
    ),
    sections: [
      {
        title: docsHoe("Verklein je afbeeldingen", "Compress your images"),
        body: docsHoe("Foto's zijn meestal het zwaarst. Verklein ze en sla ze op in een modern, licht formaat; een bezoeker ziet haast geen verschil, maar de pagina laadt merkbaar sneller.", "Photos are usually the heaviest part. Resize them and save in a modern, light format; visitors barely notice, but the page loads noticeably faster.")
      },
      {
        title: docsHoe("Laat de browser onderdelen bewaren", "Let the browser cache parts"),
        body: docsHoe("Zet caching aan, zodat terugkerende bezoekers merken dat herhaalde onderdelen (logo, opmaak) niet opnieuw geladen hoeven te worden.", "Enable caching so returning visitors see that repeated parts (logo, styling) don't have to reload.")
      },
      {
        title: docsHoe("Kies host die bij je past", "Choose the right hosting"),
        body: docsHoe("Zorg dat je hosting genoeg kracht heeft voor je site én zo dicht mogelijk bij je bezoekers draait — dat scheelt direct in laadtijd.", "Make sure your hosting has enough power for your site and runs as close as possible to your visitors — it directly cuts load time.")
      },
      {
        title: docsHoe("Test en vul de grootste gaten", "Test and fix the biggest gaps"),
        body: docsHoe("Meet je site met een snelheidstest. Pak eerst de grootste vertragingen aan; kleine, technische optimalisaties kun je later altijd nog doen.", "Measure your site with a speed test. Fix the biggest slowdowns first; smaller, technical tweaks you can always do later.")
      }
    ]
  },
  {
    id: "reviews-verzamelen",
    icon: Star,
    emoji: "⭐",
    grad: "from-rose-400 to-red-500",
    title: docsHoe("Reviews verzamelen", "Gathering reviews"),
    tagline: docsHoe("Zichtbaar vertrouwen, eenvoudig opgebouwd.", "Visible trust, easily built."),
    intro: docsHoe(
      "Reviews geven nieuwe klanten vertrouwen en helpen je zichtbaarheid. Ze hoeven niet vanzelf te komen — een klein duwtje op het juiste moment werkt prima.",
      "Reviews give new clients confidence and help your visibility. They don't have to happen by themselves — a gentle nudge at the right moment works well."
    ),
    sections: [
      {
        title: docsHoe("Vraag op het juiste moment", "Ask at the right moment"),
        body: docsHoe("Vraag om een review direct nadat iemand een positieve ervaring had — dan is het enthousiasme het grootst en wordt er graag gereageerd.", "Ask for a review right after a positive experience — that's when enthusiasm is highest and people are happy to respond.")
      },
      {
        title: docsHoe("Maak het makkelijk", "Make it easy"),
        body: docsHoe("Geef een directe link of QR-code naar de review-pagina. Hoe minder stappen iemand moet zetten, hoe eerder het gebeurt.", "Give a direct link or QR code to the review page. The fewer steps someone has to take, the sooner it happens.")
      },
      {
        title: docsHoe("Bouw het rustig op", "Build it up steadily"),
        body: docsHoe("Een gezond aantal reviews in de loop van de tijd weegt zwaarder dan ineens een hoop. Kwaliteit en echtheid zijn belangrijker dan volume.", "A healthy number of reviews over time outweighs a sudden flood. Quality and authenticity matter more than volume.")
      },
      {
        title: docsHoe("Reageer op elke review", "Reply to every review"),
        body: docsHoe("Dank positieve recensies en los negatieve serieus op. Dat straalt betrokkenheid uit en moedigt anderen aan om ook te reageren.", "Thank positive ones and address negative ones seriously. That shows engagement and encourages others to respond too.")
      }
    ]
  },
];

export const kbArticleById = (id) => KB_ARTICLES.find((a) => a.id === id);