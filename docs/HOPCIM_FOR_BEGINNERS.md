# HopCIM in two minutes

**HopCIM is the design of a small chip that listens for spoken commands, such as "yes", "stop" or "on", and recognises them inside the device. It needs no internet
and no cloud.**

It is a university research project. Today it runs on a test board; it has not been made as a chip yet.

## The problem

Many products would be easier to use if you could simply speak to them: a lamp, a toy, a kitchen machine. Most voice systems send your voice to a server. That
raises three concerns: privacy, the need for a connection, and running costs.

Doing the work inside the device avoids all three. But a device that always listens must do a lot of arithmetic, all day, on a very small processor.

## The idea

In a normal computer, the numbers sit in one place and the calculator in another. Most of the effort goes into carrying numbers back and forth, like a cook who walks to
the storeroom for every single ingredient.

HopCIM puts the calculator inside the storeroom. Engineers call this *compute-in-memory*. The main processor has almost nothing left to do and can rest most of the time.

## What works today

- **It listens live.** In a first test with one speaker in a quiet room, it recognised 48 of 50 spoken commands. It knows ten words: yes, no, up, down, left, right, on, off, stop, go.
- **It scores about 9 out of 10 on a public test.** On 4,890 recordings from many speakers, it was right 91.8 % of the time.
- **It takes far less processor time.** The recognition step needs about 1,100 times fewer clock ticks than the standard software on the same small processor.
- **It does more than speech.** The same design also runs a network that recognises pictures and one that notices when a machine sounds wrong.

## What makes it different

**It gives the same answers as the original software.** Networks are often changed to fit a chip, and then they have to be tested again. HopCIM runs published networks unchanged. In our tests,
every answer was identical to the original's.

**We know the speed before we build.** For five networks, we wrote down how long each step would take, then ran the hardware and compared. Four matched exactly, step by step. The
fifth was off by 3 clock ticks out of 155,814 in total, and by at most 10 in any one step. For one key part of the design we also have a mathematical proof that its timing rules always hold. For a product team, that means fewer late surprises.

## What it is not, yet

- **Not a chip you can buy.** The test board imitates the chip.
- **No measured battery life.** We only have estimates of the power, and some existing chips made for one single job use less.
- **Not tested widely.** More speakers and noisier rooms come next. Music can still trigger a false command.
- **Only short commands.** It does not understand sentences.

## Next steps

1. Get realistic power and size figures from chip-design tools.
2. Have a second engineer rebuild a key part from our written description, to check that the description is complete.
3. Test with more people, in everyday noise.

## Five words you may hear

| Word | Meaning |
|---|---|
| **Neural network** | A program that learned from examples, here from recordings of spoken words |
| **Keyword spotting** | Listening for a few fixed words, all the time |
| **Compute-in-memory** | Doing the arithmetic where the numbers are stored |
| **FPGA board** | A test board that can be set up to behave like a chip that does not exist yet |
| **RISC-V** | A free, open standard for processors; HopCIM's small processor uses it |
