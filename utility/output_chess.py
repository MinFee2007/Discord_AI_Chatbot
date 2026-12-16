from pydantic import BaseModel, Field
from typing import Literal

class ChessGameSetup(BaseModel):
    player_color: Literal["white", "black"] | None = Field(
        default=None,
        description=(
            "The chess color the user explicitly wants to play as: 'white' or 'black'. "
            "Set to None if the user does not specify a color."
        )
    )
    bot_goes_first: bool | None = Field(
        default=None,
        description=(
            "True if the bot should make the very first move of the game, "
            "False if the user should make the very first move, "
            "or None if the user does not specify who goes first."
        )
    )
    board_setup: str = Field(
        default="rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
        description=(
            "Initial board state in Forsyth-Edwards Notation (FEN). "
            "Use 'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1' "
            "for a standard starting board unless a custom position or starting side to move is requested."
        )
    )

class ChessResponse(BaseModel):
    move: str = Field(description="The chess move you are going make. It has to be a legal move based on the board state. If you are not sure about your move, you can input 1 of the 3 recommended moves provided from the system. Always input your move based on Universal Chess Interface (UCI) protocol.")
    comment: str|None = Field(description="While having the chess game. Do keep the other player busy by talking to them. You can talk about any kind of topic. If you cannot think of anything to say, input None")