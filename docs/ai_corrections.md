# What the AI got wrong, and how it was caught

AI wrote code, tests and text in this project. Its output is a draft until it is checked. These mistakes were in a draft or in a published version. A separate review, which compared the text with the code and the results, or an automated check found them.

| What was wrong | How it was caught | What changed |
|---|---|---|
| The text said four definitions of "switched off" had been tried. The code had also been run on three more. | The review compared the text with the code | All seven are computed and published in `results/robustness.json`. For four of them the interval includes zero. |
| The text said the 80% definition gives the largest gain. The 75% definition gives more: $58,330 a week against $46,338. | Computing all seven definitions side by side | The sentence is gone. The README says why 80% is used and lists every result. |
| Starting in 11 shops was presented as a way to confirm the gain. The expected rise is 0.8% and sales drift by about 10% on their own. | The review compared the expected effect with the normal drift | The first stage is now described as a check for a large drop, not as proof of the gain. |
