// A bank: it keeps the balance of the payments and thanks the payer.
balance(0).

+payment(Amount)[source(Payer)] : balance(B)
  <- -+balance(B + Amount);
     .print("Payment of", Amount, "from", Payer);
     .send(Payer, tell, thanks(B + Amount));
     -payment(Amount)[source(Payer)].
