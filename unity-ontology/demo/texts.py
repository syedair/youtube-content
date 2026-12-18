"""Free text for support cases, fraud investigations and claims. Every line is invented and matches its row's own facts."""
import random

SHOP = "Redline Collision in Houston"  # the pattern hidden in the text: one Houston shop, crashes all over the country
SHOPS = ["Maple Street Auto Body", "Precision Collision Center", "Hometown Body Works", "Parkway Auto Repair", "Summit Collision", "Lakeside Auto Body"]
STORES = ["an electronics site", "an online shoe store", "a gaming site", "a ticket reseller", "a furniture site", "a phone store"]


def usd(cents):
    return f"${cents / 100:,.2f}"


def join(rng, *parts):
    return " ".join(rng.choice(p) if isinstance(p, (list, tuple)) else p for p in parts if p)


def support(row):
    rng = random.Random(row["case_id"])
    amount = usd(rng.randint(1200, 48000))
    fee = rng.choice(["$35.00", "$12.00", "$5.00", "$3.50"])
    days = rng.randint(2, 9)
    topic = row["topic"]
    late = (row["first_reply_at"] - row["opened_at"]).total_seconds() / 3600 > {"HIGH": 1, "MEDIUM": 8, "LOW": 24}[row["priority"]]
    grumble = rng.choice(["", "", "I've been a customer for years.", "This is the second time I've had to ask.", "Please call me after 5pm."])
    if topic == "CARD_DISPUTE":
        msg = join(rng, [f"There's a {amount} charge from {rng.choice(STORES)} that I don't recognize.", f"I was charged {amount} twice for the same order.",
                         f"I returned something {days} weeks ago and never got my {amount} back.", f"The hotel charged me {amount} after I cancelled."], grumble)
        note = join(rng, ["Checked the posting with the customer.", "Went through the last ten transactions together."], [f"Opened a dispute for {amount}.", f"Dispute raised for {amount}, receipt requested."],
                    ["Explained the 10 business day review.", "Told them a provisional credit may apply while we investigate."])
        end = rng.choice(["Merchant refunded the charge.", "Provisional credit made permanent.", "Merchant proved the sale. Customer remembered the order.", "Duplicate charge reversed."])
    elif topic == "FRAUD_REPORT":
        msg = join(rng, [f"I just saw {amount} leave my account and it wasn't me.", f"Someone is using my card. There's a {amount} purchase I never made.", "I got a code I didn't ask for and then money was gone.",
                         f"A man called saying he was from your fraud team and had me move {amount} to a 'safe account'. I think it was a scam."], ["Please block everything.", "I'm really worried.", "Can you stop it?"])
        note = join(rng, "Card blocked and new card ordered." if rng.random() < 0.7 else "Online access locked and password reset.", "Passed to Financial Crime.", ["Customer was upset, stayed on the line.", "Customer confirmed they still have the card.", "Asked them not to delete any messages."])
        end = rng.choice(["Handed over to the fraud team.", "Fraud case opened. Customer told what happens next."])
    elif topic == "APP_LOGIN":
        outage = row["opened_at"].strftime("%Y-%m-%d") in ("2026-10-06", "2026-10-07")
        msg = join(rng, ["The app just spins and then logs me out.", "I can't log in. It says 'something went wrong'.", "Face ID stopped working after the update.", "I'm locked out and rent is due today."], grumble)
        note = "Known outage on 6 October. Added the customer to the incident list." if outage else join(rng, ["Asked them to update the app.", "Reset the sign-in after checking ID.", "Removed an old phone from the profile."], ["Works now.", "Customer confirmed they can log in."])
        end = "Service restored. Apology sent." if outage else rng.choice(["Login reset.", "Fixed by updating the app.", "New device registered."])
    elif topic == "FEE_QUESTION":
        msg = join(rng, [f"Why was I charged {fee}?", f"I see a {fee} fee and nobody told me about it.", f"You took {fee} for an overdraft but my paycheck landed the same day."], grumble)
        note = join(rng, "Explained how the fee works.", ["First fee in 12 months, so it can be waived.", "Second waiver this year, so it needs a supervisor.", "Customer is better off on a different account."])
        end = rng.choice([f"{fee} fee refunded as a courtesy.", "Fee explained, no refund.", "Moved to an account with no monthly fee."])
    elif topic == "TRANSFER_DELAY":
        msg = join(rng, [f"I sent {amount} {days} days ago and it still hasn't arrived.", f"My landlord says the {amount} never came.", f"Where is my {amount} transfer?"], grumble)
        note = join(rng, ["Transfer was held for a routine check.", "Account number had a typo.", "Receiving bank had a delay."], ["Released it while on the call.", "Sent a trace request.", "Gave the customer the trace number."])
        end = rng.choice(["Transfer arrived.", "Money returned and sent again.", "Trace completed, funds credited."])
    elif topic == "LOAN_HARDSHIP":
        msg = join(rng, ["My hours were cut and I can't make this month's loan payment.", "I've missed a payment because of medical bills.", "I lost my job and need help with my loan.", "Can I move my payment date? I'm falling behind."], ["I want to sort this out.", "I don't want this to hurt my credit.", "What are my options?"])
        note = join(rng, "Went through income and spending.", ["Offered a three month reduced payment plan.", "Sent the hardship form.", "Moved the due date to after payday."], ["Customer was relieved.", "Follow-up call booked."])
        end = rng.choice(["Reduced payment plan agreed.", "Due date moved.", "Hardship form received, under review."])
    elif topic == "CARD_DECLINED":
        new = row["opened_at"].strftime("%Y-%m-%d") >= "2026-09-14"
        amount = usd(rng.randint(15500, 92000)) if new else amount
        shop = rng.choice(["a laptop", "flights", "a new phone", "hotel rooms", "concert tickets", "a birthday present"])
        msg = join(rng, [f"My card was declined buying {shop} online and I have plenty of money.", f"Declined again. I was trying to pay {amount} for {shop}.", f"Why do you keep blocking my card? I only wanted to buy {shop}.", f"Embarrassing. My card was refused online for {shop}."],
                   ["I used another bank's card instead.", "I'm thinking of moving my account.", "It worked fine until recently.", "Nobody warned me."])
        note = join(rng, ["Payment was genuine, customer confirmed it.", "Checked with the customer, it was them."], ["Blocked by the new large online purchase rule.", "Rule R-117 stopped it.", "Third one like this today."] if new else ["Card details were typed wrong.", "Daily limit reached."])
        end = rng.choice(["Payment allowed, customer told to try again.", "Purchase no longer needed, customer used another card.", "Complaint logged."])
    else:  # CARD_LOST
        msg = join(rng, ["I lost my wallet last night.", "My card was stolen at the gym.", "I left my card in a cab.", "The ATM kept my card."], ["Please cancel it.", "How fast can I get a new one?", grumble])
        note = join(rng, "Card cancelled.", ["No unknown charges so far.", "One small charge to check, passed to disputes."], ["Added the new card to their phone right away.", "Sent the new card by express mail."])
        end = rng.choice(["New card delivered.", "New card activated."])
    if late:
        note += rng.choice([" Customer complained about the wait.", " Apologized for the slow reply.", ""])
    return msg.strip(), note, (end if row["status"] == "RESOLVED" else None)


def fraud(row):
    rng = random.Random(row["case_id"])
    loss, back = usd(row["gross_loss_cents"]), usd(row["recovered_cents"])
    when, kind, status = row["loss_date"].strftime("%B %-d, %Y"), row["typology"], row["status"]
    if kind == "CARD_NOT_PRESENT":
        story = rng.choice([f"Card details were used at {rng.choice(STORES)} on {when} for {loss}. The customer still had the card.", f"{rng.randint(2, 6)} online purchases totalling {loss} went through on {when}, minutes apart. The customer did not make them.", f"A $1 test charge was followed by {loss} at {rng.choice(STORES)} on {when}."])
        proof = rng.choice(["Delivery address has no link to the customer.", "Device was never seen on this account before.", "Purchases came from a different state than the customer's phone.", "Card number appeared in a known merchant breach."])
    elif kind == "ACCOUNT_TAKEOVER":
        story = rng.choice([f"The phone number on the account was changed, then {loss} was sent out on {when}.", f"Someone reset the password from a new device and moved {loss} on {when}.", f"The customer's phone lost service on {when}. Within an hour {loss} had left the account."])
        proof = rng.choice(["Phone company confirmed a SIM swap.", "Login came from a new device and a hosting provider address.", "Customer had entered their password on a fake bank page the day before."])
    elif kind == "PAYMENT_SCAM":
        wave = row["paid_to"].startswith("LFG-") or (row["loss_date"].strftime("%Y-%m") == "2026-08" and rng.random() < 0.5)
        story = (f"The customer got a call on {when} from someone claiming to be our fraud team. They were told their account was at risk and moved {loss} to a 'safe account'." if wave else
                 rng.choice([f"The customer paid {loss} on {when} for a rental that did not exist.", f"The customer sent {loss} on {when} to someone they had met online.", f"The customer paid a fake invoice of {loss} on {when}. The supplier's email had been hacked.", f"The customer sent {loss} on {when} to an investment site that has since gone offline."]))
        proof = rng.choice(["Customer made the payment themselves under pressure.", "Caller ID was faked to show our own number.", "Receiving account was opened three weeks earlier.", "The same receiving account appears in other reports."]) + f" Money went to account {row['paid_to']}."
    elif kind == "FIRST_PARTY":
        story = rng.choice([f"The customer disputed {loss} of purchases dated {when}. Delivery records show the goods reached their home.", f"The customer ran the card up to {loss} by {when}, never made a payment, then reported it stolen.", f"A {loss} loan was taken on {when} using altered pay stubs."])
        proof = rng.choice(["The same phone made the purchases and filed the dispute.", "Signature and ID match the customer.", "Employer says the customer never worked there.", "Third similar dispute in a year."])
    else:
        story = rng.choice([f"{loss} from scam victims arrived on {when} and was withdrawn in cash within hours.", f"The account received {loss} on {when} from several people it had no link to, then sent it on.", f"{loss} came in on {when} from a hacked account and was turned into gift cards."])
        proof = rng.choice(["Customer says they were paid to 'process payments' for an online job.", "Customer lent the account to a friend for a fee.", "Login device is shared with four other accounts under review.", "Account was almost empty before the money arrived."])
    if row["ring_n"]:
        story = f"Money reported by scam victims in August arrived here and was sent on within hours, {'by wire to Norvania' if row['ring_n'] == 1 else 'to another Larkfield account'}."
        proof = "The same device signs in to several accounts under review."
    if status == "CONFIRMED":
        role = {"VIC": "The customer is a victim and is not at fault.", "SUS": "The customer is responsible.", "MUL": "The customer moved the money for others."}[row["customer_role"]]
        end = f"{proof} {role} " + (f"Recovered {back} of {loss}." if row["recovered_cents"] else "Nothing recovered.")
    elif status == "DISMISSED":
        end = "The customer approved the payment themselves, so the report was closed without a refund." if kind == "PAYMENT_SCAM" else rng.choice(["The customer later recognized the payment.", "A family member made the purchase.", "The evidence does not support fraud.", "Merchant error, already refunded."]) + ("" if kind == "PAYMENT_SCAM" else " Case closed, no fraud found.")
    else:
        end = f"Early view: {proof[0].lower() + proof[1:]} " + rng.choice(["Waiting for the receiving bank.", "Waiting for the merchant's records.", "Customer interview booked."])
    return story, end


def claim(row):
    rng = random.Random(row["claim_id"])
    cause, city, event = row["cause"], row["city"], row["event_name"]
    cost = usd(row["paid_cents"] + row["case_reserve_cents"])
    during = f" during the {event[0].lower() + event[1:]}" if event else ""
    damage = row["product"] == "AUTO" and cause in ("COLLISION", "VANDALISM", "HAIL")
    facts = {
        "COLLISION": [f"Rear-ended at a light in {city}.", f"Slid into a parked car in {city}." if row["low_temp_f"] <= 30 else f"Side impact at a junction in {city}.", f"Hit while parked in {city}, no witness.", f"Two-car collision on the freeway near {city}."],
        "GLASS": ["Stone chip spread across the windshield.", "Windshield cracked by road debris."], "VANDALISM": ["Both mirrors broken and door scratched overnight.", "Car keyed along one side."],
        "HAIL": [f"Hail damage{during}. " + ("Dents across hood and roof." if row["product"] == "AUTO" else "Roof shingles and gutters damaged.")],
        "THEFT": [f"Car stolen from the driveway in {city}." if row["product"] == "AUTO" else f"Break-in at the home in {city}. Electronics and jewelry taken."],
        "WIND": [f"Roof and fence damaged by wind{during}."], "FLOOD": [f"Ground floor flooded{during}. Flooring and drywall need replacing."], "BURST_PIPE": [f"Pipe froze and burst{during}. Water damage in kitchen and hallway."],
        "WATER_LEAK": ["Slow leak behind the dishwasher damaged the floor.", "Water heater failed and flooded the garage.", "Upstairs bathroom leaked through the ceiling."],
        "FIRE": ["Kitchen fire started on the stove.", "Electrical fire in the garage."], "ACCIDENTAL_DAMAGE": ["Laptop and phone damaged by a spill.", "TV knocked off the wall.", "Countertop cracked."]}[cause]
    shop = ""
    if damage:
        used = SHOP if rng.random() < (0.62 if row["suspect"] else 0.02 if city == "Houston" else 0) else rng.choice(SHOPS)
        shop = f"Estimate of {cost} from {used}." if row["status"] != "WITHDRAWN" else f"Estimate was from {used}."
    extra = rng.choice(["Photos match the account given.", "Police report on file.", "Customer sent photos the same day.", "Inspection done by video.", "Receipts received."])
    if row["suspect"] and rng.random() < 0.5:
        extra = rng.choice(["Photos show older damage than described.", "Policy was new when this happened.", "No police report. Customer pushed for a fast cash settlement.", "Other driver could not be reached."])
    end = {"OPEN": rng.choice(["Waiting on final invoice.", "Liability still under review.", "Second estimate requested."]), "SETTLED": "Paid and closed.", "WITHDRAWN": "Customer withdrew the claim. No payment."}[row["status"]]
    return join(rng, facts, shop, extra, end)
