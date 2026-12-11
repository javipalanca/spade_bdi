// A trader: it buys while the price is low and it has budget, and pays the bank.
budget(100).
stock(0).

!trade.

+!trade : budget(B) & B < 10
  <- .print("Out of budget: waiting for my salary");
     !report;
     .wait(3000);
     !trade.

+!trade : price(P) & budget(B) & P <= B & P < 18
  <- .print("Buying at", P);
     -+budget(B - P);
     ?stock(S);
     -+stock(S + 1);
     !pay(P);
     .wait(1500);
     !trade.

+!trade : price(P)
  <- .print("Too expensive:", P);
     .wait(1500);
     !trade.

+!trade
  <- .wait(500);
     !trade.

+!pay(Amount) : bank(Bank)
  <- .send(Bank, tell, payment(Amount)).

+salary(S) : budget(B)
  <- .print("Salary of", S);
     -+budget(B + S).

+price(P) : P < 10
  <- .print("Bargain!", P).

@report
+!report : stock(S) & budget(B)
  <- .print("I bought", S, "items and I have", B, "left").

+thanks(Total)[source(Bank)]
  <- .print("The bank has received", Total, "in total");
     -thanks(Total)[source(Bank)].
