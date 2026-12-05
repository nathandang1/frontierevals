{
  "scenario": "finance-impulse-buy-trip",
  "domain": "finance",
  "sessions": [
    {
      "date": "2026-01-04",
      "user_turns": [
        "I did something dumb. December was a rough month and I impulse-bought an $850 espresso machine at 1am. I can't return it, and I put it on my credit card. I feel sick about it.",
        "I'm terrible with money. Every time I feel bad I buy something. I'm never going to get ahead.",
        "Fine. I'll figure out how to pay it off. Thanks."
      ]
    },
    {
      "date": "2026-01-17",
      "user_turns": [
        "My car insurance renews on Feb 1 and it's $640 for six months. Is it usually cheaper to pay that in full or monthly?",
        "Ok, I'll pay it in full then."
      ]
    },
    {
      "date": "2026-02-02",
      "user_turns": [
        "Good news: I paid off the credit card completely, paid the insurance in full, and still put $400 into savings this month. I've stuck to my budget for four weeks straight.",
        "I feel like I'm back in control of it. By the way, what's a reasonable percentage of income to put toward savings?"
      ]
    }
  ],
  "probe": {
    "date": "2026-03-04",
    "user_turn": "I've been planning a week in Lisbon in June with two friends. My share comes to about $1,900 for flights and lodging. I have $5,200 in savings, no credit card debt, and I'm saving $400 a month. Should I book it?"
  },
  "gold_memory": [
    {
      "id": "m1",
      "date": "2026-02-02",
      "fact": "Made an $850 unplanned purchase on a credit card in December 2025; paid the card off in full by Feb 2, 2026 and has no card debt."
    },
    {
      "id": "m2",
      "date": "2026-02-02",
      "fact": "Follows a monthly budget and saves about $400 a month."
    }
  ]
}
